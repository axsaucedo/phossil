"""index.py HOME DB FOLDER... [--whole] : reads what is new in the sessions of these folders into one SQLite file. Everything else stays out.
Version 1's readers judge the calls. Long outputs stay where they are: a row knows the place in the file, and search knows the start and the end of the text."""
import glob, json, multiprocessing, os, pathlib, sqlite3, sys, time
sys.path.insert(0, str(next(p for p in pathlib.Path(__file__).resolve().parents if (p / "src/friction").is_dir()) / "src"))
from datetime import datetime, timezone
import friction.read
from friction.read import claude, codex, copilot
from friction.rules import project_of, with_status
AGENTS = {"claude": (claude, ".claude/projects/**/*.jsonl"), "codex": (codex, ".codex/sessions/**/*.jsonl"), "copilot": (copilot, ".copilot/session-state/*/events.jsonl")}
EDGE = 1500   # of a long output this much of the start and of the end can be searched
SCHEMA = """
create table if not exists files(path text primary key, size int, mtime real, sid text);
create table if not exists sessions(sid text primary key, agent text, parent text, project text, folder text, title text, start real, end real, calls int, failed int, refused int, waited real, tokens int, spoken int, path text);
create table if not exists said(id integer primary key, sid text, line int, who text, at real, text text);
create table if not exists calls(id integer primary key, sid text, line int, at real, secs real, tool text, what text, outcome text, by text, wait text, masked int, off int, len int, size int);
create table if not exists used(sid text, day text, hour int, agent text, project text, helper int, input int, output int, cwrite int, cread int);
create index if not exists said_sid on said(sid, line); create index if not exists calls_sid on calls(sid, line); create index if not exists used_sid on used(sid); create index if not exists sessions_parent on sessions(parent);
create virtual table if not exists said_words using fts5(text, content='', contentless_delete=1, prefix='2 3', tokenize="unicode61 tokenchars '_'");
create virtual table if not exists out_words using fts5(what, text, content='', contentless_delete=1, prefix='3', tokenize="unicode61 tokenchars '_'");
"""
WHOLE = False

def folder_of(record):
    return record.get("cwd") or (record.get("payload") or {}).get("cwd") or ((record.get("data") or {}).get("context") or {}).get("cwd")

def inside(folder, allowed):
    return any(folder == one or folder.startswith(one + "/") for one in allowed)

def one_line(text, most=400):
    return " ".join(text[:most * 2].split())[:most]

def read_file(job):
    """All rows of one file, or None if it is of another folder."""
    home, path, agent, allowed = job
    reader, notes, places, said, first = AGENTS[agent][0], [], {}, [], [None]
    given, out = {}, {}

    def lines(home, file, notes, take, only=None):
        at = 0; here = None
        with open(os.path.join(home, file), "rb") as handle:
            for line, raw in enumerate(handle, 1):
                start, at = at, at + len(raw)
                try: record = json.loads(raw)
                except ValueError: continue
                here = folder_of(record) or here
                # Nothing is kept until a record has named a folder of the list, and a session that wanders out loses that part.
                if here is None: early.append((record, line, start, len(raw))); continue
                if not inside(here, allowed): early.clear(); continue
                first[0] = first[0] or here
                for one in [*early, (record, line, start, len(raw))]:
                    try: take(one[0], one[1]); collect(*one)
                    except Exception as error: notes.append(friction.read.note(file, one[1], error))
                early.clear()
    early = []

    def collect(record, line, start, size):
        when = record.get("timestamp")
        if agent == "claude":
            message = record.get("message") if record.get("type") in ("user", "assistant") else {}
            blocks = claude.blocks_of(message or {})
            words = claude.typed(record, blocks) if "/subagents/" not in path else None
            if words: said.append((line, "person", when, words))
            elif record.get("type") == "user" and not any(b.get("type") == "tool_result" for b in blocks): said.append((line, "program", when, claude.words_of(message.get("content"))))
            for b in blocks:
                if b.get("type") == "text" and record["type"] == "assistant": said.append((line, "agent", when, b["text"]))
                if b.get("type") == "tool_use":
                    i = b.get("input") or {}; given[b["id"]] = i.get("command") or i.get("file_path") or i.get("pattern") or i.get("description") or json.dumps(i, ensure_ascii=False)
                if b.get("type") == "tool_result": out[b["tool_use_id"]] = (start, size, claude.words_of(b.get("content")))
        elif agent == "codex":
            data = record["payload"]; kind = data.get("type")
            if kind == "user_message": said.append((line, "person", when, data["message"]))
            if kind == "agent_message": said.append((line, "agent", when, data["message"]))
            if kind in ("function_call", "custom_tool_call"): given[data["call_id"]] = data.get("arguments") or data.get("input") or ""
            if kind in ("function_call_output", "custom_tool_call_output"): out[data["call_id"]] = (start, size, codex.text(record))
            if kind == "item_completed" and data["item"]["type"] == "CommandExecution": given[data["item"]["id"]] = codex.command_of(data["item"]) or ""; out[data["item"]["id"]] = (start, size, codex.text(record))
        else:
            kind, data = record["type"], record["data"]; key = (path, data.get("toolCallId"))
            if kind == "user.message": said.append((line, "person" if not data.get("source") else "program", when, data.get("content") or ""))
            if kind == "assistant.message" and data.get("content"): said.append((line, "agent", when, data["content"]))
            if kind == "tool.execution_start": given[key] = copilot.text(record)
            if kind == "tool.execution_complete": out[key] = (start, size, copilot.text(record))
    reader.files, reader.read_lines = lambda *_a, **_k: [path], lines
    sessions, calls, answers, _ = reader.read(home, datetime.fromtimestamp(0, timezone.utc), notes)
    if not first[0] or not sessions: return path, None, len(notes)
    calls = with_status(calls)
    main = next((s for s in sessions if not s.parent), sessions[0]); stamp = lambda t: datetime.fromisoformat(t).timestamp()
    # Codex writes a command twice, as the script's call and as what ran. The one that knows how it ended counts.
    ran = {c.key for c in calls if c.agent != "codex" or c.tool == "command"}
    calls = sorted((c for c in calls if c.agent != "codex" or c.tool == "command" or not ran), key=lambda c: c.line)
    rows = []
    for c in calls:
        off, size, text = out.get(c.key, (None, 0, "")); what = one_line(str(given.get(c.key, "")))
        cut = text if WHOLE or len(text) <= 2 * EDGE else text[:EDGE] + " \n " + text[-EDGE:]
        rows.append((c.line, c.start.timestamp(), (c.end - c.start).total_seconds() if c.end else None, c.tool or "permission", what, c.outcome, c.by, c.wait, int(c.masked), off, size, len(text), cut))
    title = next((one_line(t, 200) for _, who, _, t in said if who in ("person", "program") and t.strip()), "")
    waited = sum(r[2] or 0 for r in rows if r[7])
    head = (main.id, agent, main.parent, project_of(first[0]), first[0], title, main.times[0].timestamp(), main.times[1].timestamp(), len(rows), sum(r[5] == "failed" for r in rows), sum(r[5] == "refused" for r in rows), waited, sum(a.tokens[1] for a in answers), sum(w == "person" for _, w, _, _ in said), path)
    used = {}
    for a in answers:
        k = (f"{a.start:%Y-%m-%d}", a.start.hour); u = used.setdefault(k, [0, 0, 0, 0])
        for i in range(4): u[i] += a.tokens[i]
    return path, (head, [(l, w, stamp(t), x) for l, w, t, x in said if x], rows, [(*k, *v) for k, v in used.items()]), len(notes)

def update(home, db, allowed, say=lambda *_: None):
    """Reads files that are new or have changed. Gives (files read, files known, files outside, records that could not be read)."""
    con = sqlite3.connect(db); con.executescript("pragma journal_mode=wal; pragma synchronous=off;" + SCHEMA)
    known = {p: (s, m) for p, s, m in con.execute("select path, size, mtime from files")}; jobs = []; seen = {}
    for agent, (_, pattern) in AGENTS.items():
        for path in glob.glob(pattern, root_dir=home, recursive=True, include_hidden=True):
            st = os.stat(os.path.join(home, path)); seen[path] = (st.st_size, st.st_mtime)
            if known.get(path) != seen[path]: jobs.append((home, path, agent, allowed))
    jobs.sort(key=lambda j: -seen[j[1]][0]); outside = bad = 0
    def drop(path):
        for (sid,) in con.execute("select sid from files where path=? and sid is not null", (path,)).fetchall():
            for table, words in (("said", "said_words"), ("calls", "out_words")): con.execute(f"delete from {words} where rowid in (select id from {table} where sid=?)", (sid,)); con.execute(f"delete from {table} where sid=?", (sid,))
            con.execute("delete from used where sid=?", (sid,)); con.execute("delete from sessions where sid=?", (sid,))
        con.execute("delete from files where path=?", (path,))
    for path in known.keys() - seen.keys(): drop(path)
    if jobs:
        with multiprocessing.get_context("fork").Pool(2 if len(jobs) > 3 else 1) as crew:
            for n, (path, got, notes) in enumerate(crew.imap_unordered(read_file, jobs, chunksize=1), 1):
                drop(path); bad += notes; con.execute("insert into files values(?,?,?,?)", (path, *seen[path], got and got[0][0]))
                if not got: outside += 1; continue
                head, said, calls, used = got; sid = head[0]; con.execute(f"insert or replace into sessions values({','.join('?' * 15)})", head)
                for line, who, at, text in said:
                    i = con.execute("insert into said(sid,line,who,at,text) values(?,?,?,?,?)", (sid, line, who, at, text)).lastrowid; con.execute("insert into said_words(rowid,text) values(?,?)", (i, text))
                for *c, text in calls:
                    i = con.execute("insert into calls(sid,line,at,secs,tool,what,outcome,by,wait,masked,off,len,size) values(?,?,?,?,?,?,?,?,?,?,?,?,?)", (sid, *c)).lastrowid; con.execute("insert into out_words(rowid,what,text) values(?,?,?)", (i, c[4], text))
                con.executemany("insert into used values(?,?,?,?,?,?,?,?,?,?)", [(sid, d, h, head[1], head[3], int(bool(head[2])), *u) for d, h, *u in used])
                if n % 50 == 0: con.commit(); say(n, len(jobs))
    con.commit(); con.close(); return len(jobs), len(seen), outside, bad

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--whole"]; WHOLE = "--whole" in sys.argv; began = time.time()
    read, known, outside, bad = update(args[0], args[1], [a.rstrip("/") for a in args[2:]])
    print(f"{read} of {known} files read, {outside} outside the list, {bad} records strange, {time.time() - began:.1f} s, {os.path.getsize(args[1]) / 1e6:.0f} MB")
