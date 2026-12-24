#!/usr/bin/env python3
"""Group friction in Claude Code sessions by cause, with fixed rules and no model.

groups.py DIR              ranked groups: counts and file:line only
groups.py DIR --text N     the text behind group N (or "top" for the first 15)
groups.py DIR --split      one group per category, not one per target
"""
import datetime as dt
import glob
import itertools
import json
import os
import re
import shlex
import sys
from collections import Counter, defaultdict

TOP = 15
SHELL = {"Bash", "PowerShell"}
EDITS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
# Programs whose first word is a subcommand. For all others the first word is an argument and may be private.
MULTI = set("make just task go git gh npm pnpm yarn bun cargo docker podman kubectl helm pip pip3 uv poetry terraform brew systemctl bundle rails mix dotnet gradle mvn ph".split())
DEEPER = {("docker", "compose"), ("npm", "run"), ("pnpm", "run"), ("yarn", "run"), ("go", "tool"), ("uv", "run"), ("gh", "pr"), ("gh", "run")}
WRAP = {"sudo", "time", "nohup", "exec", "command", "env", "timeout", "nice", "xargs"}
MINOR = {"cd", "echo", "export", "set", "source", "true", "sleep", "tail", "head", "cat", "ls", "pwd", "kill", "wait", "mkdir", "rm"}

CATEGORIES = [(n, re.compile(p, re.I | re.M)) for n, p in [
    ("timeout", r"timed out after|^Command timed out|deadline exceeded"),
    ("edit missed", r"string to replace not found|old_string|has not been read|modified since read|matches of the string"),
    ("tool missing", r"command not found|executable file not found|not installed|No module named|unknown command|No rule to make target"),
    ("no connection", r"connection refused|could not connect|connect: |Read timed out|no such host"),
    ("permission", r"permission denied|not permitted|EACCES"),
    ("check failed", r"^FAILED |^--- FAIL|^FAIL\b|\d+ failed|assert"),
    ("not found", r"no such file|not found|does not exist|cannot find"),
    ("exception", r"Traceback|panic:|Exception|Error:"),
]]
MASKED = re.compile(r"^(FAIL\b|--- FAIL|make: \*\*\*|Traceback \(most|panic: |FAILED )", re.M)
KEYLINE = re.compile(r"error|fail|refused|timed out|not found|missing|denied|stale|cannot|can't|must|required|expected|unknown|no such|instead|run '", re.I)
NOT_RUN = re.compile(r"doesn't want to proceed|was rejected|permission to use|denied by|has been denied|requires approval|Request interrupted|blocked by", re.I)

STOP = "[Request interrupted by user"
AT_START = re.compile(r"\W*(no|nope|not|stop|wait|hang on|hold on|wrong|don't|do not|undo|revert|please (don't|do not|revert|undo|stop))\b", re.I)
ANYWHERE = re.compile(r"\b(don't|do not|didn't|did you|you (don't|didn't|forgot|missed|broke)|why (is|are|did|does|do)|not that|revert|undo|never|i (said|meant|asked)|again|though|wrong|still (not|broken|fails)|should(n't| not| have)|nothing .{0,40} should|instead of|that's (the|not))\b", re.I)
NEW_WISH = re.compile(r"\b(scratch that|changed my mind|on second thought|sorry for|new requirement|actually, (scratch|let's|make))\b|^\W*actually\b", re.I)
WORDS = set("""a about above after again all already also always an and any are as at be because been before being but by can could did do does
doesn don each else even every few first for from get gets go goes going good had has have here how i if in into is isn it its just keep know last let like
ll look make me more most much my need needs never new no not now of off ok on once one only or other our out over own please put re right run said same
see should so some something still such sure take than thanks that the their them then there these they thing things this those though through time to too
two up us use used uses using ve very want was way we well were what when where which while who why will with without would yes yet you your didn won
change changes changed file files line lines code test tests work works add added""".split())


def when(r):
    return dt.datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")).timestamp()


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") for b in content or [] if isinstance(b, dict) and b.get("type") == "text")


def command_name(command):
    """Program and subcommand of the part that does the work. Arguments and assignments are dropped."""
    command = command.split("<<")[0]
    try:
        lex = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=";&|()<>")
        lex.whitespace_split = True
        words = list(lex)
    except ValueError:
        words = command.split()
    parts, piped = [[]], False
    for w in words:
        if set(w) <= set(";&|()") and w:
            piped = w == "|"
            parts.append([])
        elif not piped:  # what follows a pipe only filters
            parts[-1].append(w)
    names = [n for n in map(one_name, parts) if n]
    main = [n for n in names if n.split()[0] not in MINOR]
    return (main or names or ["?"])[-1]


def one_name(words):
    words = list(words)
    while words and (re.match(r"\w+=", words[0]) or words[0] in WRAP or re.fullmatch(r"-\S+|\d+[smh]?", words[0])):
        words.pop(0)
    if not words:
        return None
    prog, rest = os.path.basename(words[0]), words[1:]
    if re.fullmatch(r"python[\d.]*", prog):
        if rest[:1] == ["-m"] and len(rest) > 1:
            return one_name(rest[1:]) if rest[1] in ("pytest", "pip", "unittest") else "python -m " + rest[1]
        script = rest[0] if rest and rest[0].endswith(".py") else ""
        return ("python " + os.path.basename(script)).strip()
    if prog in MULTI:
        subs = [w for w in rest if re.fullmatch(r"[a-z][\w:.-]*", w)]
        depth = 2 if subs and (prog, subs[0]) in DEEPER else 1
        return " ".join([prog] + subs[:depth])
    return prog if re.fullmatch(r"[\w.+-]+", prog) else "?"


class Call:
    def __init__(self, r, b, where, session):
        self.name, self.input = b["name"], b.get("input") or {}
        self.where, self.session, self.start, self.end = where, session, when(r), when(r)
        self.out, self.failed, self.refused, self.tokens, self.after = "", False, False, 0, ""
        cwd = r.get("cwd") or ""
        path = self.input.get("file_path") or self.input.get("notebook_path") or self.input.get("path")
        if self.name in SHELL:
            self.key = ("shell", command_name(self.input.get("command", "")))
        elif path:
            self.key = ("edit" if self.name in EDITS else "read", os.path.relpath(path, cwd) if cwd and path.startswith(cwd + "/") else path)
        else:
            self.key = ("tool", self.name)
        self.cwd = cwd

    @property
    def body(self):
        return " ".join(str(v) for v in self.input.values())

    def category(self):
        return next((n for n, p in CATEGORIES if p.search(self.out)), "exit code only")


def read(folder):
    """Every session as one list of ("call", Call) and ("owner", where, text) and ("agent", where, text) in time order."""
    seen, total = set(), Counter()
    sessions, usage, by_answer = defaultdict(list), {}, defaultdict(list)
    for path in sorted(glob.glob(folder + "/**/*.jsonl", recursive=True)):
        sub = "/subagents/" in path
        session = path.split("/subagents/")[0].split("/")[-1].removesuffix(".jsonl")
        calls = {}
        for n, line in enumerate(open(path, encoding="utf-8"), 1):
            r = json.loads(line)
            if not r.get("timestamp") or r.get("uuid") in seen:
                continue
            seen.add(r.get("uuid"))
            where, m, stream = (path, n), r.get("message") or {}, sessions[session]
            content = m.get("content")
            blocks = content if isinstance(content, list) else []
            if r["type"] == "assistant":
                usage[m.get("id")] = sum(v for k, v in (m.get("usage") or {}).items() if k.endswith("tokens") and isinstance(v, int))
                if text_of(content).strip():
                    stream.append((when(r), n, "agent", where, text_of(content), path))
                for b in blocks:
                    if b.get("type") == "tool_use":
                        c = calls[b["id"]] = Call(r, b, where, session)
                        by_answer[m.get("id")].append(c)
                        stream.append((when(r), n, "call", where, c, path))
            elif r["type"] == "user":
                for b in blocks:
                    c = calls.get(b.get("tool_use_id"))
                    if b.get("type") == "tool_result" and c:
                        c.end, c.out, c.result_at = when(r), text_of(b.get("content")), where
                        flagged = bool(b.get("is_error"))
                        c.refused = flagged and bool(r.get("toolDenialKind") or NOT_RUN.search(c.out[:400]))
                        c.failed = not c.refused and (flagged or c.name in SHELL and bool(MASKED.search(c.out)) and command_name(c.input.get("command", "")).split()[0] not in MINOR | {"git", "grep", "rg"})
                typed = text_of(content).strip()
                human = (r.get("origin") or {"kind": "human"}).get("kind") == "human"
                if typed and human and not sub and not r.get("isMeta") and not typed.startswith("<") and not r.get("isCompactSummary"):
                    stream.append((when(r), n, "owner", where, typed, path))
            elif r["type"] == "attachment":
                a = r.get("attachment") or {}
                if a.get("type") == "queued_command" and (a.get("origin") or {}).get("kind") == "human":
                    stream.append((when(r), n, "owner", where, text_of(a.get("prompt")), path))
    for answer, tokens in usage.items():
        total["all"] += tokens
        for c in by_answer[answer]:
            c.tokens = tokens / len(by_answer[answer])
    return {s: sorted(v, key=lambda e: e[:2]) for s, v in sessions.items()}, total["all"]


def code_words(text):
    """Words that look like a name in code: in backticks, or with a sign inside."""
    quoted = " ".join(re.findall(r"`([^`]+)`", text))
    return {w.strip(".") for w in re.findall(r"[\w./-]{3,}", quoted)} | {w.strip(".") for w in re.findall(r"\w+[_./-][\w./-]*\w", text)}


def pointed_at(message, calls):
    """The call the owner most likely means: the one that shares most names with the message, else the last edit, else the last command."""
    names = code_words(message)
    phrases = re.findall(r"`([^`]+)`", message)
    plain = set(re.findall(r"[a-z]{4,}", message.lower()))
    def score(c):
        target = c.key[1]
        near = 3 * any(w in target for w in names) + any(p in target for p in phrases) or 2 * (re.split(r"[/.]", target)[-2:][0] in plain)
        return near + sum(1 for w in names if w in c.body and w not in target)
    work = [c for c in calls if c.key[0] in ("edit", "shell")]
    if not work:
        return None
    if calls[-1].refused:
        return calls[-1]
    best = max(work, key=lambda c: (score(c), c.key[0] == "edit", c.start))
    return best


def events(sessions):
    """Yield (key, category, session, pointer, call or None, notes)."""
    corrections = []
    for session, stream in sessions.items():
        calls, turn, undo, row, first, last_text, failed_open = [], [], {}, [], True, None, []
        interrupted = False
        for _, _, kind, where, item, path in stream:
            if kind == "agent":
                if calls and not calls[-1].after:
                    calls[-1].after = item
                last_text = item
                continue
            if kind == "owner":
                if item.startswith(STOP):
                    interrupted = True
                    if calls and not calls[-1].refused:
                        yield calls[-1].key, "stopped by the owner", session, where, calls[-1], {}
                    continue
                head = item[:300]
                wrong = not first and not NEW_WISH.search(head) and (interrupted or AT_START.match(head) or ANYWHERE.search(head))
                if wrong:
                    c = pointed_at(item, turn or calls)
                    corrections.append((session, where, item, c))
                    if c:
                        yield c.key, "corrected", session, where, c, {"owner": item}
                    work = [x for x in turn if x.key[0] in ("edit", "shell") and not x.refused]
                    if work and work[-1].key[0] == "edit" and last_text and not interrupted:  # a closing message after the edit
                        yield ("agent", "ends its turn on an edit with no run after it"), "corrected", session, where, work[-1], {"agent": last_text, "owner": item}
                first, interrupted, turn = False, False, []
                continue
            c = item
            calls.append(c)
            turn.append(c)
            last_text = None
            if c.refused:
                yield c.key, "refused", session, c.result_at, c, {}
            if c.failed:
                notes = {}
                failed_open.append((c, notes))
                yield c.key, c.category(), session, c.result_at, c, notes
                if c.key[0] == "shell":
                    for f in named_files(c):
                        yield ("edit", f), "named in a failure", session, c.result_at, c, notes
                row = row + [c] if row and row[-1].name == c.name else [c]
                if len(row) == 3:
                    yield c.key, "three in a row", session, c.result_at, c, {}
            elif c.name in {x.name for x in row}:
                row = []
            if c.key[0] == "edit" and not c.failed and not c.refused:
                failed_open = []
                old, new = c.input.get("old_string"), c.input.get("new_string")
                if old and (c.key[1], new, old) in undo:
                    yield c.key, "undone", session, c.where, c, {}
                undo[(c.key[1], old, new)] = c
            elif c.key[0] == "shell" and not c.failed and not c.refused:
                # The same work passes when it is started in another way, with no edit in between.
                for bad, notes in failed_open:
                    if "passes" not in notes and bad.key[0] == "shell" and bad.input["command"] != c.input["command"] and bad.key[1] in c.out + c.input["command"] and not re.search(r"\bFAIL|\b[1-9]\d* failed", c.out):
                        notes["passes"] = c
            if c.key[0] == "shell" and re.search(r"(^|[;&|\s])sleep \d", c.input.get("command", "")):
                yield c.key, "waiting", session, c.where, c, {}
            elif c.key[0] == "shell" and not c.failed and c.end - c.start > 120:
                yield c.key, "over two minutes", session, c.where, c, {}
    yield from themes(corrections)


def named_files(c):
    found = []
    for w in re.findall(r"[\w./-]+/[\w.-]+\.[a-z]{1,5}\b", c.out):
        w = w.removeprefix(c.cwd + "/").removeprefix("./")
        if not w.startswith("/") and "site-packages" not in w and w not in found:
            found.append(w)
    return found[:3]


def themes(corrections):
    """Two words that the owner uses together in corrections of three or more sessions, whatever the file."""
    pairs = defaultdict(list)
    for n, (_, _, text, _) in enumerate(corrections):
        words = {w for w in re.findall(r"[a-z]{2,}", text.lower().replace("_", " ")) if w not in WORDS}
        for pair in itertools.combinations(sorted(words), 2):
            pairs[pair].append(n)
    size = lambda ns: len({corrections[n][0] for n in ns})
    covered = set()
    for pair, ns in sorted(pairs.items(), key=lambda p: (-size(p[1]), -len(p[1]), p[0])):
        if size(ns) >= 3 and len(set(ns) & covered) * 2 < len(ns):
            covered |= set(ns)
            for n in ns:
                session, where, text, c = corrections[n]
                yield ("owner says", " + ".join(pair)), "corrected", session, where, c, {"owner": text}


def group(folder, split):
    sessions, total = read(folder)
    groups = defaultdict(list)
    for key, category, *rest in events(sessions):
        groups[key + ((category,) if split else ())].append((category, *rest))
    ranked = sorted(groups.items(), key=lambda g: (-len({e[1] for e in g[1]}), -len(g[1]), g[0]))
    # Two names for the same set of events are one group.
    merged = {}
    for key, es in ranked:
        merged.setdefault(frozenset((e[1], e[2]) for e in es), []).append((key, es))
    ranked = [((*same[0][0][:2], "".join(f"  = {k[0]}: {k[1]}" for k, _ in same[1:]), *same[0][0][2:]), same[0][1]) for same in merged.values()]
    return ranked, total, len(sessions)


def show(folder, where):
    return f"{os.path.relpath(where[0], folder)[:8] if '/' not in os.path.relpath(where[0], folder) else os.path.relpath(where[0], folder)}:{where[1]}"


def short(text, limit):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit] + "..."


def key_lines(out):
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    hits = [l for l in lines if KEYLINE.search(l)]
    return list(dict.fromkeys(short(l, 200) for l in (hits or lines[-3:])))[:5]


def main(argv):
    folder, split = argv[0].rstrip("/"), "--split" in argv
    ranked, total, count = group(folder, split)
    want = argv[argv.index("--text") + 1] if "--text" in argv else None
    if want is None:
        print(f"{count} sessions, {len(ranked)} groups. A group in one session only is marked 'once': no claim that it repeats.\n")
    for rank, (key, es) in enumerate(ranked, 1):
        if rank > TOP and want != str(rank):
            continue
        if want not in (None, "top", str(rank)):
            continue
        n = len({e[1] for e in es})
        calls = {id(e[3]): e[3] for e in es if e[3]}.values()
        minutes = sum(c.end - c.start for c in calls) / 60
        share = 100 * sum(c.tokens for c in calls) / (total or 1)
        kinds = ", ".join(f"{k} {v}" for k, v in Counter(e[0] for e in es).most_common())
        print(f"{rank:2}. {key[0]}: {key[1]}{key[2]}  [{kinds}]\n    {n} sessions, {len(es)} events, {minutes:.1f} min, {share:.1f}% of tokens{', once' if n == 1 else ''}")
        print("    " + " ".join(dict.fromkeys(show(folder, e[2]) for e in es)))
        if want is None:
            continue
        for category, _, where, c, notes in es:
            print(f"    - {show(folder, where)} {category}" + (f" | {c.name} {short(c.input.get('command') or c.key[1], 160)}" if c else ""))
            if "owner" in notes:
                if "agent" in notes:
                    print(f"        agent: {short(notes['agent'], 200)}")
                print(f"        owner: {short(notes['owner'], 400)}")
            elif c and (c.failed or c.refused) and category != "three in a row":
                for l in key_lines(c.out):
                    print(f"        output: {l}")
                if c.after:
                    print(f"        agent: {short(c.after, 250)}")
                if "passes" in notes:
                    p = notes["passes"]
                    print(f"        passes when run as: {short(p.input['command'], 160)}\n          its first line: {short((p.out.splitlines() or [''])[0], 160)}")


if __name__ == "__main__":
    main(sys.argv[1:])
