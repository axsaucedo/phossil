"""check.py PROGRAM [NAME...] : drives the real program from outside, on made-up sessions, and compares with who knows better.
Each check says who that is: program (another program, run live), files (the session files themselves, read here), os (what the system says), ours (our own rule)."""
import base64, collections, datetime, glob, hashlib, json, os, pathlib, random, re, shlex, shutil, signal, sqlite3, subprocess, sys, tempfile, termios, time, traceback
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent.parent; sys.path.insert(0, str(HERE)); sys.dont_write_bytecode = True
from pane import Pane
PROGRAM = os.path.abspath(sys.argv[1]); WORK = pathlib.Path(tempfile.mkdtemp(prefix="check-", dir=ROOT / "tmp")); HOME = WORK / "home"; INDEX = WORK / "index.db"
CHECKS = []; ESC = chr(27)
# They name the folders of real sessions, and a viewer with a fault could follow them although --home is given.
for name in ("CLAUDE_CONFIG_DIR", "CODEX_HOME"): os.environ.pop(name, None)
class NotHere(Exception): """A program that a check needs is missing on this machine."""
def check(source):
    def keep(f): CHECKS.append((f.__name__.replace("_", " "), source, f)); return f
    return keep

def run(*args, home=HOME, index=INDEX, ok=True, **more):
    done = subprocess.run([PROGRAM, *args, "--home", str(home), "--index", str(index), "--no-ph"], capture_output=True, text=True, timeout=120, **more)
    assert not ok or done.returncode == 0, (args, done.stderr); return done
def ask(*args, **more): return json.loads(run(*args, "--json", **more).stdout)
def view(*args, home=HOME, index=INDEX, size=(150, 42), ph=None): return Pane([PROGRAM, *args, "--home", str(home), "--index", str(index), *(["--ph", ph] if ph else ["--no-ph"])], size)
def records(path): return [json.loads(line) for line in open(path)]
def claude(sid, *rows, folder="/work/own/check", home=HOME):
    """Writes a session of Claude Code from short rows, or adds to it. A row is a text of the person, or (kind, ...)."""
    path = pathlib.Path(home) / ".claude/projects" / folder.replace("/", "-") / f"{sid}.jsonl"; path.parent.mkdir(parents=True, exist_ok=True); n = len(records(path)) if path.exists() else 0; out = []
    for row in rows:
        n += 1; base = {"uuid": f"{sid}-{n}", "sessionId": sid, "cwd": folder, "entrypoint": "cli", "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 600 + n)) + ".000Z"}
        answer = lambda block: {**base, "type": "assistant", "message": {"id": f"m{sid}{n}", "model": "claude-opus-4-5", "role": "assistant", "content": [block], "usage": {"input_tokens": 10, "output_tokens": 7, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}}}
        if isinstance(row, str): out.append({**base, "type": "user", "message": {"role": "user", "content": row}})
        elif row[0] == "say": out.append(answer({"type": "text", "text": row[1]}))
        elif row[0] == "call": out.append(answer({"type": "tool_use", "id": row[1], "name": "Bash", "input": {"command": row[2]}}))
        elif row[0] == "back": out.append({**base, "type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": row[1], "content": row[2], "is_error": len(row) > 3}]}})
    with open(path, "a") as f: f.writelines(json.dumps(r) + "\n" for r in out)
    return path
def everything():
    """The session files by the id of their session, found here with nothing of the program's."""
    found = {}
    for path in glob.glob(f"{HOME}/.claude/projects/**/*.jsonl", recursive=True) + glob.glob(f"{HOME}/.codex/sessions/**/*.jsonl", recursive=True) + glob.glob(f"{HOME}/.copilot/session-state/*/events.jsonl"):
        key = os.path.basename(os.path.dirname(path)) if path.endswith("events.jsonl") else os.path.basename(path)[:-6]; found[key[-36:] if key.startswith("rollout") else key] = path
    return found

# ---- counts

@check("program")
def calls_and_failures_are_those_of_friction():
    """Version 1 was written apart from these readers, and compared with ccusage and jq on real files."""
    done = subprocess.run([sys.executable, "-B", "-m", "friction", "calls", "--home", str(HOME), "--since", "2026-01-01", "--until", "2027-12-31", "--json"], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(ROOT / "src")}, timeout=120)
    theirs = collections.Counter(); data = json.loads(done.stdout); rows = data if isinstance(data, list) else next(v for v in data.values() if isinstance(v, list) and v and "agent" in v[0])
    for r in rows:
        for what in ("calls", "failed", "refused"): theirs[r["agent"], what] += r[what]
    ours = {(a["agent"], what): a[what] for a in ask("index")["agents"] for what in ("calls", "failed")}
    assert ours and all(theirs[k] == n for k, n in ours.items()), (ours, theirs)
    assert ask("usage")["refused"] == sum(n for (_, what), n in theirs.items() if what == "refused")

@check("program")
def tokens_are_those_of_ccusage():
    env = {"PATH": os.environ["PATH"], "HOME": str(HOME), "CLAUDE_CONFIG_DIR": str(HOME / ".claude"), "CODEX_HOME": str(HOME / ".codex"), "TZ": "UTC", "LOG_LEVEL": "0"}
    done = subprocess.run(["ccusage", "claude", "daily", "--json", "--offline", "--since", "2026-01-01", "--until", "2027-12-31"], capture_output=True, text=True, env=env, cwd=HOME, timeout=300); assert done.returncode == 0, done.stderr
    total = json.loads(done.stdout)["totals"]; ours = ask("usage", "a:claude"); assert total["outputTokens"], "ccusage saw nothing: " + done.stdout[:300]
    assert [ours["tokens"][k] for k in ("input", "output", "cache_written", "cache_read")] == [total[k] for k in ("inputTokens", "outputTokens", "cacheCreationTokens", "cacheReadTokens")], (ours["tokens"], total)
    assert abs(ours["list_price"] - total["totalCost"]) < 0.01 * total["totalCost"], (ours["list_price"], total["totalCost"])

@check("files")
def every_session_is_there_once():
    found = everything(); ours = [s["id"] for s in ask("find", "is:all", "--limit", "100000")["sessions"]]
    assert sorted(ours) == sorted(found), (len(ours), len(found))

@check("files")
def an_answer_in_several_records_counts_once():
    home = WORK / "h1"; path = claude("aaaa1111", "hello", ("say", "one"), home=home); r = records(path)[-1]; r["uuid"] = "other"; r["message"]["usage"]["output_tokens"] = 50
    with open(path, "a") as f: f.write(json.dumps(r) + "\n")
    assert ask("usage", home=home, index=WORK / "h1.db")["tokens"]["output"] == 50

@check("files")
def a_forked_session_does_not_count_twice():
    home = WORK / "h2"; path = claude("bbbb1111", "hello", ("call", "t1", "ls"), ("back", "t1", "a.txt"), ("say", "one"), home=home); shutil.copy(path, path.with_name("bbbb2222.jsonl"))
    u = ask("usage", home=home, index=WORK / "h2.db"); assert (u["calls"], u["tokens"]["output"]) == (1, 14), u

def raw(home, agent, name, *rows):
    """A session of Codex or Copilot from its bare records."""
    path = pathlib.Path(home) / (f".codex/sessions/2026/12/24/rollout-2026-12-24T10-00-00-{name}.jsonl" if agent == "codex" else f".copilot/session-state/{name}/events.jsonl"); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps({"timestamp": f"2026-12-24T10:00:{n:02}.000Z", **r}, separators=(",", ":")) + "\n" for n, r in enumerate(rows))); return path

@check("files")
def how_each_agent_says_that_a_call_failed():
    """Codex says it in the head of the output, in its metadata, or in a later record. Copilot tells a refusal twice."""
    home = WORK / "h20"; more = dict(home=home, index=WORK / "h20.db"); item = lambda **p: {"type": "response_item", "payload": p}; call = lambda id: item(type="function_call", call_id=id, name="exec_command", arguments='{"cmd":"make"}'); out = lambda id, text: item(type="function_call_output", call_id=id, output=text)
    raw(home, "codex", "c1", {"type": "session_meta", "payload": {"id": "c1", "cwd": "/w/a", "source": "cli"}}, call("1"), out("1", "Wall time: 1 s\nProcess exited with code 2\nOutput:\nno"), call("2"), out("2", '{"output":"no","metadata":{"exit_code":1}}'), call("3"), out("3", "Wall time: 1 s\nProcess exited with code 0\nOutput:\nProcess exited with code 5"),
        call("4"), out("4", "Process running with session ID 7"), {"type": "event_msg", "payload": {"type": "item_completed", "item": {"type": "CommandExecution", "id": "4", "status": "failed", "aggregated_output": "late end"}}})
    tool = lambda kind, **d: {"type": kind, "data": d}
    raw(home, "copilot", "p1", tool("user.message", content="go"), tool("tool.execution_start", toolCallId="a", toolName="bash", arguments={"command": "rm x"}), tool("permission.completed", toolCallId="a", result={"kind": "denied-interactively-by-user"}), tool("tool.execution_complete", toolCallId="a", success=False, error={"code": "denied", "message": "no"}),
        tool("tool.execution_start", toolCallId="b", toolName="bash", arguments={"command": "rm y"}), tool("permission.completed", result={"kind": "denied-by-rules"}), tool("tool.execution_complete", toolCallId="b", success=False, error={"code": "denied", "message": "no"}))
    assert [i["outcome"] for i in ask("show", "c1", **more)["items"]] == ["failed", "failed", "ok", "failed"]; assert ask("find", '"late end"', **more)["found"] == 1
    assert [(i["outcome"], i["refused_by"]) for i in ask("show", "p1", **more)["items"][1:]] == [("refused", "owner"), ("refused", "rule")]; u = ask("usage", **more); assert (u["calls"], u["failed"], u["refused"]) == (6, 3, 2), u

@check("ours")
def a_worktree_belongs_to_its_project():
    home = WORK / "h44"; more = dict(home=home, index=WORK / "h44.db")
    for n, folder in enumerate(("/w/shop", "/w/shop/.github/worktrees/fix-1", "/w/shop/.claude/worktrees/b/src")): claude(f"aaaa444{n}", ("say", "one"), folder=folder, home=home)
    assert ask("find", "is:all p:shop", **more)["found"] == 3; assert [p["project"] for p in ask("usage", **more)["projects"]] == ["shop"]

@check("ours")
def the_usual_folders_and_those_that_the_agents_are_told():
    """With a made-up HOME, since no other option says where the usual folders are."""
    home, away = WORK / "h45", WORK / "h45b"; claude("aaaa4545", "at home", home=home); claude("bbbb4545", "far away", home=away); raw(away, "codex", "cccc4545", {"type": "session_meta", "payload": {"id": "cccc4545", "cwd": "/w/a", "source": "cli"}}, {"type": "event_msg", "payload": {"type": "user_message", "message": "far too"}})
    def ids(**env):
        done = subprocess.run([PROGRAM, "find", "is:all", "--json", "--no-ph"], capture_output=True, text=True, timeout=60, env={"PATH": os.environ["PATH"], "HOME": str(home), **env}); assert done.returncode == 0, done.stderr
        return sorted(s["id"] for s in json.loads(done.stdout)["sessions"])
    assert ids() == ["aaaa4545"]; assert ids(CLAUDE_CONFIG_DIR=str(away / ".claude"), CODEX_HOME=str(away / ".codex")) == ["aaaa4545", "bbbb4545", "cccc4545"]
    assert oct((home / "Library/Caches/agent-sessions/index.db").stat().st_mode & 0o777) == "0o600"

@check("files")
def odd_records_and_files_do_not_stop_the_reading():
    home = WORK / "h21"; more = dict(home=home, index=WORK / "h21.db"); path = claude("aaaa2121", "first", home=home); folder = path.parent
    with open(path, "ab") as f:
        base = {**records(path)[0], "uuid": "q"}; line = lambda text, **m: json.dumps({**base, **m, "message": {"role": "user", "content": text}}).encode() + b"\n"
        f.write(line("odd time", timestamp="2026-12-25T10:00:00+0" + chr(233) + ":00")); f.write(line("half HERE emoji").replace(b"HERE", bytes([92]) + b"ud83d")); f.write(line("whole HERE emoji").replace(b"HERE", bytes([92]) + b"ud83d" + bytes([92]) + b"ude00")); f.write(line("broken HERE byte").replace(b"HERE", b"\xff")); f.write(b"no json\n[]\nnull\n" + bytes(100) + b"\n"); f.write(line("the last"))
    os.mkfifo(folder / "pipe.jsonl"); (folder / "link.jsonl").symlink_to(path); (home / ".claude/projects/again").symlink_to(folder); (folder / "empty.jsonl").touch(); shut = claude("bbbb2121", "shut away", home=home); shut.chmod(0)
    out = run("index", **more).stdout; assert "1 file can't be read" in out, out; shut.chmod(0o644)
    assert sorted(s["id"] for s in ask("find", "", **more)["sessions"]) == ["aaaa2121", "bbbb2121"]; texts = [i["text"] for i in ask("show", "aaaa", **more)["items"]]
    assert len(texts) == 6 and texts[1] == "odd time" and texts[2].startswith("half ") and texts[3] == "whole " + chr(0x1F600) + " emoji" and texts[4].endswith(" byte") and texts[5] == "the last", texts

@check("files")
def the_fork_keeps_the_count_when_the_first_goes():
    home = WORK / "h22"; more = dict(home=home, index=WORK / "h22.db"); a = claude("aaaa2222", "hello", ("call", "t1", "ls"), ("back", "t1", "no", True), ("say", "one"), home=home); ask("index", **more); b = a.with_name("bbbb2222.jsonl"); shutil.copy(a, b)
    numbers = lambda: (lambda u: (u["calls"], u["failed"], u["tokens"]["output"]))(ask("usage", **more)); assert numbers() == (1, 1, 14); a.unlink(); assert numbers() == (1, 1, 14); shutil.copy(b, a); assert numbers() == (1, 1, 14); b.write_text(b.read_text().replace("hello", "other")); assert numbers() == (1, 1, 14)

@check("published")
def money_by_model_and_for_the_longer_cache():
    """https://platform.claude.com/docs/en/about-claude/pricing : Opus 4.1 input $15, Haiku 4.5 output $5, Opus 4.5 writes to the cache at $6.25 for five minutes and $10 for an hour, for a million tokens."""
    home = WORK / "h23"; more = dict(home=home, index=WORK / "h23.db"); path = claude("aaaa2323", ("say", "a"), ("say", "b"), ("say", "c"), home=home); rows = records(path)
    for r, model, use in zip(rows, ("claude-opus-4-1", "claude-haiku-4-5", "claude-opus-4-5"), ((1_000_000, 0, 0, 0), (0, 100_000, 0, 0), (0, 0, 2_000_000, 1_000_000))): r["message"]["model"] = model; r["message"]["usage"] = {"input_tokens": use[0], "output_tokens": use[1], "cache_creation_input_tokens": use[2], "cache_read_input_tokens": 0, "cache_creation": {"ephemeral_1h_input_tokens": use[3], "ephemeral_5m_input_tokens": use[2] - use[3]}}
    path.write_text("".join(json.dumps(r) + "\n" for r in rows)); want = 15 + 0.5 + 6.25 + 10; assert abs(ask("usage", **more)["list_price"] - want) < 1e-6; assert abs(ask("show", "aaaa", **more)["list_price"] - want) < 1e-6
    # One model has several names, and one that has no price is not left out without a word.
    home = WORK / "h43"; path = claude("aaaa4343", *[("say", "a")] * 4, home=home); rows = records(path)
    for r, model in zip(rows, ("claude-opus-4-1-20250805", "bedrock/anthropic.claude-opus-4-1", "claude-opus-4.1", "made-up-9")): r["message"]["model"] = model; r["message"]["usage"] = {"input_tokens": 1_000_000, "output_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}
    path.write_text("".join(json.dumps(r) + "\n" for r in rows)); u = ask("usage", home=home, index=WORK / "h43.db"); assert (round(u["list_price"], 6), u["tokens_without_price"]) == (45, 1_000_000) and sorted(m["model"] for m in u["models"]) == ["claude-opus-4-1", "made-up-9"], u

@check("ours")
def filters_count_or_are_refused():
    home = WORK / "h24"; more = dict(home=home, index=WORK / "h24.db"); claude("aaaa2424", ("call", "t1", "ls"), ("back", "t1", "x", True), home=home); claude("bbbb2424", ("call", "t2", "ls"), ("back", "t2", "x"), home=home, folder="/work/own/other")
    for q, n in (("", 2), ("p:other", 1), ("is:failed", 1), ("is:helper", 0), ("is:starred", 0), ("a:codex", 0)): assert ask("usage", q, **more)["calls"] == n, q
    for words in (("usage", "is:nonsense"), ("usage", "barn"), ("find", "is:fialed")): done = run(*words, ok=False, **more); assert done.returncode == 1 and done.stderr.startswith("sessions: "), done
    for word in ("d:x", "since:monday"): done = run("usage", word, ok=False, **more); assert (done.returncode, done.stderr) == (1, f"sessions: {word} needs a number, such as d:7, d:12h or d:2w\n"), done
    assert ask("find", "...", **more)["found"] == 0
    # A day begins at midnight where he is, and not in Greenwich.
    midnight = subprocess.run([PROGRAM, "usage", "d:1", "--json", "--home", str(home), "--index", str(WORK / "h24-tokyo.db"), "--no-ph"], capture_output=True, text=True, env={**os.environ, "TZ": "Asia/Tokyo"}); u = json.loads(midnight.stdout); assert bool(u["sessions"]) == bool(u["calls"]), u

# ---- search

@check("files")
def a_search_finds_what_is_in_the_files():
    """Ten words from anywhere in the files, also from the middle of long outputs, against a plain search through all files."""
    texts = {key: open(path).read().lower() for key, path in everything().items()}; dice = random.Random(3); words = set()
    while len(words) < 10:
        text = texts[dice.choice(sorted(texts))]; at = dice.randrange(len(text)); words |= {w for w in re.findall(r"\b[a-z]{9,}\b", text[at:at + 300])[:1] if not re.search("uuid|content|message|session|timestamp|assistant|parent|thropic|aggregated|completed|execution", w)}
    for word in sorted(words):
        theirs = {key for key, text in texts.items() if re.search(rf"(?<![a-z0-9]){word}(?![a-z0-9])", text.replace("\\n", " "))}; ours = {s["id"] for s in ask("find", word, "--limit", "100000")["sessions"]}
        assert ours == theirs, (word, ours ^ theirs)

@check("files")
def words_quotes_and_filters():
    home = WORK / "h3"; more = dict(home=home, index=WORK / "h3.db")
    claude("cccc1111", "the red fox", ("call", "t1", "make test"), ("back", "t1", "No module named 'yellow_bird'", True), home=home); claude("cccc2222", "a fox that is red", folder="/work/own/other", home=home); claude("cccc3333", "nothing here", home=home)
    ids = lambda q: sorted(s["id"][-4:] for s in ask("find", q, **more)["sessions"])
    assert ids("red fox") == ["1111", "2222"]; assert ids('"red fox"') == ["1111"]; assert ids("yellow_bird") == ["1111"]; assert ids('"yellow bird"') == ["1111"]; assert ids("RED p:other") == ["2222"]
    assert ids("is:failed") == ["1111"]; assert ids("fox a:codex") == []; assert ids("d:1") == ["1111", "2222", "3333"]; assert ids("*") == []; assert ids("(fox AND NOT NEAR zebra") == []

@check("files")
def what_was_written_long_commands_and_other_scripts_are_found():
    home = WORK / "h25"; more = dict(home=home, index=WORK / "h25.db"); path = claude("aaaa2525", ("call", "t1", "cat <<E\n" + "word " * 900 + "lastword\nE"), ("call", "t2", "x"), "".join(map(chr, (0x8BF7, 0x5E2E, 0x6211, 0x4FEE, 0x590D, 0x6570, 0x636E, 0x5E93))), ("back", "t1", "ModuleNotFoundError: a/b"), home=home); rows = records(path)
    rows[1]["message"]["content"][0].update(name="Write", input={"file_path": "/w/a.py", "content": "def peregrine(): pass"}); path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    for word in ("lastword", "peregrine", "".join(map(chr, (0x6570, 0x636E, 0x5E93))), "".join(map(chr, (0x8BF7, 0x5E2E)))): assert ask("find", word, **more)["found"] == 1, word
    assert ask("find", "".join(map(chr, (0x5E93, 0x6570))), **more)["found"] == 0; assert "lastword" in run("show", "aaaa", "--call", "1", **more).stdout
    v = view(home=home, index=WORK / "h25.db"); v.until("1 session").key("\r"); v.until("esc back").key("/"); v.key("NotFound"); v.key("\r"); v.until("ModuleNotFoundError"); v.end()

@check("ours")
def typing_narrows_the_list_and_enter_stands_at_the_place():
    v = view(); v.until("mossgate").key("heliotrop"); v.until(lambda s: re.search(r"\b[1-9] sessions?, \d+ ms", s)); shown = int(re.search(r"(\d+) sessions?,", v.screen())[1])
    assert shown == ask("find", "heliotrope")["found"], v.screen()
    v.key("\r"); v.until("esc back").until("heliotrope"); assert v.end() == 0

@check("files")
def what_a_call_printed_is_shown_whole():
    home = WORK / "h4"; lines = [f"line {n} of the output" for n in range(300)]; claude("dddd1111", "go", ("call", "t1", "make long"), ("back", "t1", "\n".join(lines)), home=home)
    claude("dddd2222", ("call", "t2", "cat /work/own/check/src/deep.py && cat /work/own/other/far.py"), home=home); v = view(home=home, index=WORK / "h4.db"); v.until("2 sessions").key("deep"); v.until("❯ deep").until("1 session, "); v.key("\r"); v.until("cat src/deep.py && cat /work/own/other/far.py"); v.end(); (home / ".claude/projects/-work-own-check/dddd2222.jsonl").unlink()
    out = run("show", "dddd", "--call", "2", home=home, index=WORK / "h4.db").stdout; assert out.splitlines()[1:] == lines
    v = view(home=home, index=WORK / "h4.db"); v.until("1 session").key("\r"); v.until("make long").key("/"); v.key("line 250"); v.key("\r"); v.until("line 250 of the output"); v.end()

# ---- while agents work

@check("files")
def a_session_that_grows_is_followed():
    home = WORK / "h5"; index = WORK / "h5.db"; claude("eeee1111", "first words", ("call", "t1", "make build"), home=home); v = view(home=home, index=index); v.until("first words").key("\r"); v.until("make build")
    claude("eeee1111", ("back", "t1", "built in 3 s"), ("say", "It is built."), "now the tests", home=home); v.until("It is built.").until("now the tests"); assert v.end() == 0
    items = ask("show", "eeee1111", "--output", home=home, index=index)["items"]; assert [i.get("text") or i["output"] for i in items] == ["first words", "built in 3 s", "It is built.", "now the tests"], items
    assert ask("find", '"built in 3"', home=home, index=index)["found"] == 1
    whole = ask("show", "eeee1111", "--output", home=home, index=WORK / "h5b.db")["items"]; assert whole == items, "read in parts is not the same as read at once"

@check("files")
def a_line_that_is_half_written_is_read_when_it_is_whole():
    home = WORK / "h6"; more = dict(home=home, index=WORK / "h6.db"); path = claude("ffff1111", "one", home=home); line = json.dumps({**records(path)[0], "uuid": "z", "message": {"role": "user", "content": "two halves"}}) + "\n"
    with open(path, "a") as f: f.write(line[:40])
    assert len(ask("show", "ffff", **more)["items"]) == 1
    with open(path, "a") as f: f.write(line[40:])
    assert [i["text"] for i in ask("show", "ffff", **more)["items"]] == ["one", "two halves"]

@check("files")
def a_file_that_goes_or_is_written_anew():
    home = WORK / "h7"; more = dict(home=home, index=WORK / "h7.db"); a = claude("aaaa7777", "stays", home=home); b = claude("bbbb7777", "goes away", home=home); assert ask("find", "", **more)["found"] == 2
    b.unlink(); a.unlink(); claude("aaaa7777", "other", home=home)
    assert [s["title"] for s in ask("find", "", **more)["sessions"]] == ["other"]; assert ask("find", "goes", **more)["found"] == ask("find", "stays", **more)["found"] == 0

@check("ours")
def two_viewers_at_once():
    home = WORK / "h8"; index = WORK / "h8.db"; claude("aaaa8888", "at first", home=home)
    # Another viewer that makes the same new index holds it for a moment. This one has to wait for it.
    new = WORK / "h8-new.db"; other = sqlite3.connect(new, isolation_level=None); other.execute("begin immediate")
    start = subprocess.Popen([PROGRAM, "index", "--home", str(home), "--index", str(new), "--no-ph"], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True); until = time.time() + 2
    while start.poll() is None and time.time() < until: time.sleep(0.02)
    early = start.poll(); other.execute("commit"); other.close(); said = start.communicate(timeout=60)[1]; assert early is None and start.returncode == 0, (early, start.returncode, said)
    one, two = view(home=home, index=index), view(home=home, index=index); one.until("at first"); two.until("at first")
    claude("bbbb8888", "came later", home=home); one.until("came later"); two.until("came later"); assert one.end() == 0
    claude("cccc8888", "after the first ended", home=home); two.until("after the first ended", 40); assert two.end() == 0

@check("ours")
def an_old_index_is_made_again_and_no_other_file_is_touched():
    index = WORK / "h9.db"; before = ask("index", index=index)["agents"]; db = sqlite3.connect(index); db.execute("pragma user_version=0"); db.commit(); db.close(); assert ask("index", index=index)["agents"] == before
    text = WORK / "letter.txt"; text.write_text("not a database, and dear to someone\n" * 200); other = WORK / "other.db"; db = sqlite3.connect(other); db.executescript("create table files(a); insert into files values('mine');"); db.close()
    for path in (text, other): was = path.read_bytes(); done = run("index", index=path, ok=False); assert done.returncode == 1 and str(path) in done.stderr and path.read_bytes()[100:] == was[100:], done.stderr
    db = sqlite3.connect(other); assert db.execute("select a from files").fetchall() == [("mine",)]

# ---- the terminal

RLO, PDF, ZERO, ACUTE = chr(0x202E), chr(0x202C), chr(0x200B), chr(0x301)
EVIL = f"red {ESC}[31m title {ESC}]0;owned{chr(7)} bell {chr(7)} clear {ESC}[2J up {ESC}[5A back {chr(8)}{chr(8)} wide 漢字 e{ACUTE} right {RLO}abc{PDF} zero {ZERO} end"
@check("ours")
def text_of_a_session_cannot_steer_the_terminal():
    home = WORK / "h10"; claude("aaaa1010", EVIL, ("call", "t1", "echo " + EVIL), ("back", "t1", EVIL + "\r\n" + EVIL), ("say", EVIL), home=home); v = view(home=home, index=WORK / "h10.db"); v.until("red title"); v.key("\r"); v.until("esc back"); v.key(ESC + "[B"); v.key(ESC + "[B"); v.key("n"); v.key("/"); v.key("bell"); v.key("\r"); v.settle()
    assert not [c for c in (chr(7), chr(8), RLO, ESC + "]") if c in v.raw] and "owned" not in v.screen() and v.raw.count(ESC + "[2J") <= 2, v.screen(); assert v.widest() <= 150; v.end()
    out = run("show", "aaaa", "--output", home=home, index=WORK / "h10.db").stdout; assert ESC not in out and chr(7) not in out

@check("ours")
def names_cannot_steer_the_terminal_or_a_shell():
    home = WORK / "h26"; more = dict(home=home, index=WORK / "h26.db"); bad = f"x{ESC}]0;owned{chr(7)}y"; path = claude("aaaa2626", ("call", "t1", bad), ("back", "t1", bad), home=home); rows = records(path)
    for r in rows: r["cwd"] = "/w/" + bad; r["gitBranch"] = bad; r["sessionId"] = "gg; echo pwned " + bad
    rows[0]["message"]["content"][0]["name"] = bad; rows[0]["message"]["model"] = bad; path.write_text("".join(json.dumps(r) + "\n" for r in rows)); one = ask("find", "", **more)["sessions"][0]; assert one["resume"] is None, one
    for args in (("find", ""), ("show", "gg", "--output"), ("usage",), ("index",)): out = run(*args, **more).stdout; assert ESC not in out and chr(7) not in out, args
    v = view(home=home, index=WORK / "h26.db"); v.until("1 session").key("\x0f"); v.until("no id that one could go on with"); v.key("\r"); v.settle(); assert chr(7) not in v.raw and ESC + "]" not in v.raw; v.end()
    v = Pane([PROGRAM, "show", "gg", "--call", "1", "--home", str(home), "--index", str(WORK / "h26.db"), "--no-ph"], (80, 24)); v.settle(1); assert "xy" in v.raw and chr(7) not in v.raw, repr(v.raw)
    # The folder stands in the command to go on, which he may paste. The words are those that a shell would make of it.
    home = WORK / "h47"; folder = "/w/it's; here"; claude("aaaa4747", "hello", folder=folder, home=home); assert shlex.split(ask("find", "", home=home, index=WORK / "h47.db")["sessions"][0]["resume"]) == ["cd", folder, "&&", "claude", "--resume", "aaaa4747"]

@check("ours")
def keys_with_option_slow_pastes_and_tiny_panes():
    v = view(size=(80, 3)); v.until("session"); v.key("zzzqq"); v.settle(0.5); assert v.end() == 0
    v = view(); v.until("mossgate")
    for k in (ESC + "b", ESC + chr(127), ESC + "x"): v.key(k)
    v.key("two"); v.key(ESC + "b"); v.settle(0.3); assert "two" in v.line(1); [v.key(chr(127)) for _ in range(3)]
    os.write(v.fd, (ESC + "[200~helio").encode()); time.sleep(0.4); os.write(v.fd, ("trope\r\x03 end" + ESC + "[201~").encode()); v.until("heliotrope"); v.settle(0.3); assert "end" in v.line(1), v.line(1); assert v.end() == 0

@check("ours")
def a_session_that_goes_while_it_is_read():
    home = WORK / "h27"; a = claude("aaaa2727", "the first one", home=home); v = view(home=home, index=WORK / "h27.db"); v.until("1 session").key("\r"); v.until("esc back").until("the first one"); a.unlink(); claude("bbbb2727", "the second one", home=home); v.until("this session is gone", 40); assert "second" not in v.screen(); v.key(ESC); v.until("the second one"); v.end()

@check("ours")
def enter_before_the_search_has_a_hit_opens_it_when_it_comes():
    """The word and Enter go in one write, so the key is there before any hit. No title has the word."""
    home = WORK / "h28"; claude("aaaa2828", "the first one", ("say", "a walrus stood here"), home=home); v = view(home=home, index=WORK / "h28.db"); v.until("1 session"); os.write(v.fd, b"walrus\r"); v.until("esc back").until("a walrus stood here"); v.end()
    # Once nothing was found, that Enter is over: a session that comes later doesn't open by itself.
    v = view(home=home, index=WORK / "h28.db"); v.until("1 session"); os.write(v.fd, b"zebra\r"); v.until("nothing found"); v.settle(); claude("bbbb2828", "the later one", ("say", "a zebra came by"), home=home); v.until("the later one", 40); v.settle(); assert "esc back" not in v.screen(), v.screen(); v.end()

@check("ours")
def no_line_is_wider_than_the_pane():
    for size in ((300, 80), (150, 42), (101, 30), (99, 30), (80, 24), (60, 20), (40, 12), (24, 8), (10, 4), (3, 2)):
        v = view(size=size); v.settle(0.8)
        for keys in ("", "no", "\r", "f", ESC, "\t", ESC + "[C", "\t", ESC + "[6~", "\t", ESC + "OP"):
            if keys: v.key(keys)
            v.settle(0.15); assert v.widest() <= size[0], (size, keys, v.widest()); assert max((y for y, _ in v.cells), default=0) <= size[1], (size, keys)
        assert v.end() == 0, size

@check("ours")
def the_pane_can_change_its_size_at_any_time():
    v = view(); v.until("mossgate").key("\r"); v.settle()
    for size in ((70, 20), (200, 60), (30, 10), (120, 40)): v.resize(*size); v.settle(0.5); assert v.widest() <= size[0], (size, v.widest()); assert v.screen().strip(), size
    assert v.end() == 0

@check("os")
def the_terminal_is_given_back_however_it_ends():
    for how in ("\x03", ESC, signal.SIGTERM, signal.SIGHUP, signal.SIGINT, signal.SIGQUIT):
        v = view(); v.until("mossgate"); assert not termios.tcgetattr(v.fd)[3] & termios.ECHO
        if isinstance(how, str): code = v.end(how)
        else: os.kill(v.pid, how); code = v.end("")
        assert v.raw.rstrip().endswith(ESC + "[?1049l") and ESC + "[?25h" in v.raw[-80:] and ESC + "[?1000l" in v.raw[-80:], repr(v.raw[-80:]); assert code == 0, (how, code)

@check("os")
def keys_are_answered_at_once():
    """Each of these changes the picture. A busy machine makes single ones slow, so the middle one counts."""
    home = WORK / "h12"; [claude(f"s{n:07}", f"session number {n}", ("say", "\n".join(f"line {k}" for k in range(300))), home=home) for n in range(60)]
    v = view(home=home, index=WORK / "h12.db"); v.until("60 sessions").settle(1); took = [v.key(k) for k in [ESC + "[B"] * 20 + ["\r"] + [ESC + "[B"] * 9 + ["\r"] + [ESC + "[6~"] * 5]; took.sort(); assert took[len(took) // 2] < 0.05, took
    began = time.time(); [os.write(v.fd, (ESC + "[B").encode()) for _ in range(200)]; v.settle(0.1); assert time.time() - began < 3; v.end()

@check("ours")
def reading_a_session_with_the_keys():
    home = WORK / "h11"; rows = ["one"]
    for n in range(8): rows += [("call", f"t{n}", f"step {n}"), ("back", f"t{n}", f"out {n}", *([True] if n == 5 else []))]
    claude("aaaa1111b", *rows, ("say", "All done."), "two", "\n".join(f"long {n}" for n in range(60)), home=home); v = view(home=home, index=WORK / "h11.db"); v.until("1 session").key("\r"); v.until("8 calls").until("1 failed"); assert "step 3" not in v.screen()
    v.key("f"); v.until("step 5").until("out 5"); v.key("n"); v.until("two"); v.key("n"); v.until("long 3").key(ESC + "[F"); v.until("more lines"); v.key("p"); v.key("n"); v.key("\r"); v.key(ESC + "[F"); v.until("long 59"); v.key("g"); v.until("one")
    # A word that stands where the mark is counts as the first place, and enter again goes to the next one.
    marked = lambda s: next((line for line in s.split("\n") if line.startswith("▎")), ""); v.key("/"); v.key("on"); v.key("\r"); v.settle(); assert "one" in marked(v.screen()), v.screen(); v.key("\r"); v.until(lambda s: "All done." in marked(s)); v.key("\r"); v.until(lambda s: "long" in marked(s)); v.key(ESC); v.key("q"); v.until("search all")
    # The command to go on is whole, its second line can be run as it is copied, and escape puts it away without ending the viewer.
    claude("cccc1111", "far away", folder="/work/own/" + "deep/" * 30 + "end", home=home); v.key("far"); v.until("far away"); v.key("\x0f"); v.until(lambda s: "deep/end' &&" in s and "claude --resume cccc1111" in [line.strip() for line in s.split("\n")]); v.key(ESC); v.until(lambda s: "--resume" not in s); assert "far away" in v.screen(); v.end()

@check("ours")
def clicks_and_the_wheel():
    v = view(); v.until("mossgate").settle(0.5); second = v.line(4); v.key(ESC + "[<0;20;4M"); v.settle(); v.key(ESC + "[<0;20;4M"); v.until("esc back"); assert v.line(3)[4:20].strip() in second, (v.line(3), second)
    v.key(ESC + "[<65;20;10M"); v.key(ESC + "[<0;18;1M"); v.until("when you write"); v.key(ESC + "[<0;28;1M"); v.until("list prices"); v.end()

@check("ours")
def helpers_runs_and_stars():
    helper = glob.glob(f"{HOME}/.claude/projects/*/*/subagents/*.jsonl")[0]; parent = helper.split("/")[-3]
    assert ask("show", os.path.basename(helper)[:-6])["helper_of"] == parent; assert all(s["helper_of"] for s in ask("find", "is:helper", "--limit", "9999")["sessions"]); assert not any(s["helper_of"] for s in ask("find", "", "--limit", "9999")["sessions"])
    v = view(); v.until("mossgate").key("\x13"); v.until("★"); v.key("is:starred"); v.until(lambda s: re.search(r" 1 session", s)); v.end()
    # The arrow shows the helpers under a session that a search found, too.
    home = WORK / "h40"; one = claude("eeee1111", "find the walrus", home=home); under = one.parent / "eeee1111/subagents/agent-a1.jsonl"; under.parent.mkdir(parents=True); under.write_text(json.dumps({**records(one)[0], "isSidechain": True, "agentId": "a1", "uuid": "h1", "message": {"role": "user", "content": "count the seals"}}) + "\n")
    v = view(home=home, index=WORK / "h40.db"); v.until("1 session").key("walrus"); v.settle(); assert "count the seals" not in v.screen(); v.key(ESC + "[C"); v.until("↳ count the seals").until(" 1 session"); v.key(ESC + "[D"); v.until(lambda s: "↳" not in s); v.end()
    # As soon as the details stand beside the list, the list still has its numbers: calls, failures, age.
    v = view(size=(100, 30)); v.until("mossgate").until("│ "); assert re.search(r" [\d,]+ +(\d+ +)?(\d+[mhdw]|now) +│", v.line(3)), v.line(3); v.end()
    v = view("is:starred"); v.until(lambda s: re.search(r" 1 session", s)); v.key("\x13"); v.key("x"); v.key(chr(127)); v.until("nothing found"); v.end()

@check("ours")
def stars_of_two_viewers_are_all_kept():
    """Each reads the stars when it starts, and the other one's are not written over. They stay when the index is deleted."""
    home = WORK / "h46"; index = WORK / "h46.db"; more = dict(home=home, index=index); claude("aaaa4646", "the first", home=home); claude("bbbb4646", "the second", ("say", "yes"), home=home); one, two = view(**more), view(**more); one.until("2 sessions"); two.until("2 sessions")
    one.key("\x13"); one.until("★"); two.key(ESC + "[B"); two.key("\x13"); two.until("★"); one.end(); two.end()
    for path in WORK.glob("h46.db*"): path.unlink()
    assert sorted(s["id"] for s in ask("find", "is:starred", **more)["sessions"]) == ["aaaa4646", "bbbb4646"], index.with_suffix(".stars").read_text()

@check("ours")
def stars_that_cant_be_read_stay():
    index = WORK / "stars.db"; kept = index.with_suffix(".stars"); old = b"one\ntwo \xff\n"; kept.write_bytes(old)
    v = view(index=index); v.until("mossgate").key("\x13"); v.until("the star can't be kept"); v.end(); assert kept.read_bytes() == old, kept.read_bytes()

# ---- its place in the world

@check("os")
def it_opens_no_connection_and_writes_only_its_index():
    shape = lambda: {p: (hashlib.sha1(open(p, "rb").read()).hexdigest(), os.stat(p).st_mtime_ns) for p in everything().values()}
    before = shape(); folder = WORK / "only"; folder.mkdir(); profile = WORK / "no.sb"; profile.write_text(f'(version 1)(allow default)(deny network*)(deny file-write*)(allow file-write* (subpath "{folder.resolve()}") (subpath "/dev"))')
    done = subprocess.run(["/usr/bin/sandbox-exec", "-f", profile, PROGRAM, "index", "--home", str(HOME), "--index", str(folder / "i.db"), "--no-ph"], capture_output=True, text=True, timeout=120); assert done.returncode == 0, done.stderr
    assert shape() == before; assert oct((folder / "i.db").stat().st_mode & 0o777) == "0o600"

@check("program")
def live_panes_of_ph_and_the_way_there():
    """A ph of our own, in a folder of its own, with fake agents. A real ph is never spoken to."""
    real = shutil.which("ph"); missing = [name for name, there in (("ph", real), ("/usr/bin/clang", os.path.exists("/usr/bin/clang"))) if not there]
    if missing: raise NotHere(" and ".join(missing))
    work = pathlib.Path(tempfile.mkdtemp(prefix="p", dir=ROOT / "tmp")); daemon = window = link = None
    try:
        for d in ("h/.ph", "conf/sessions"): (work / d).mkdir(parents=True)
        subprocess.run(["/usr/bin/clang", "-O1", "-o", work / "claude", HERE / "fake_claude.c"], check=True); env = {"HOME": f"{work}/h", "PATH": "/usr/bin:/bin", "SHELL": "/bin/sh", "TMPDIR": str(work), "LANG": "en_US.UTF-8", "TERM": "xterm-256color", "PH_DIR": f"{work}/h/.ph", "PH_NO_PHANTOM": "1", "CLAUDE_CONFIG_DIR": f"{work}/conf"}
        # A socket's path has room for 104 letters, so a short link stands for the folder.
        link = pathlib.Path(tempfile.mkdtemp(prefix="ph")) / "w"; link.symlink_to(work); env["PH_SOCK"] = f"{link}/s"
        (work / "ph").write_text("#!/bin/sh\nexec /usr/bin/env -i " + " ".join(f"{k}='{v}'" for k, v in env.items()) + f" {real} \"$@\"\n"); (work / "ph").chmod(0o755); ph = lambda *a: subprocess.run([work / "ph", *a], capture_output=True, text=True, timeout=90).stdout
        ids = [s["id"] for s in ask("find", "a:claude", "--limit", "6")["sessions"]][3:5]; daemon = subprocess.Popen([real, "daemon", env["PH_SOCK"], f"{work}/h/.ph/layout.json", f"{work}/h/.ph/log.jsonl"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1.5)
        say = base64.b64encode(b"May I delete the old backup?").decode(); asks = ph("new", "--", str(work / "claude"), ids[0], "blocked", "question", say).strip(); assert asks; works = ph("new", "--", str(work / "claude"), ids[1], "working").strip()
        v = view(ph=str(work / "ph")); v.until("waits for you", 60).until("May I delete the old backup?"); assert "●" in v.line(3), v.screen(); v.key("\x0f"); v.until(f"went to {asks}"); assert [p["pane"] for p in json.loads(ph("ls", "--json")) if p["focused"]] == [asks]
        v.key("is:live"); v.until(lambda s: " 2 sessions" in s); v.end()
        # In a popup, which stands before every pane, it ends too, and the session has the keys.
        window = Pane([str(work / "ph"), "attach"]); window.settle(2); ph("focus", works)
        over = ph("popup", PROGRAM, "is:live", "--home", str(HOME), "--index", str(INDEX), "--ph", str(work / "ph")).strip(); end = time.time() + 20
        while "May I delete the old backup?" not in ph("read", over) and time.time() < end: window.settle()
        window.key("\x0f"); panes = lambda: json.loads(ph("ls", "--json")); end = time.time() + 10
        while any(p["tab_name"] == "popup" for p in panes()) and time.time() < end: window.settle()
        assert [p["pane"] for p in panes() if p["focused"]] == [asks], window.screen()
    finally:
        if window: os.kill(window.pid, signal.SIGTERM); window.end("")
        if daemon: daemon.terminate(); daemon.wait(10)
        if link: shutil.rmtree(link.parent, ignore_errors=True)
        shutil.rmtree(work, ignore_errors=True)

@check("os")
def the_short_texts_of_the_skill_are_readable_by_their_owner_only():
    """They hold what was typed, like the index."""
    home = WORK / "h41"; claude("dddd4141", "count the oysters", ("say", "nine"), home=home); out = WORK / "short" / "texts"
    done = subprocess.run([sys.executable, "-B", ROOT / "skills/friction/shorten.py", "/work/own/check", "3", out, "--home", home], capture_output=True, text=True, timeout=60); assert done.returncode == 0, done.stderr
    [text] = out.iterdir(); assert "count the oysters" in text.read_text(); assert [oct(p.stat().st_mode & 0o777) for p in (out, text)] == ["0o700", "0o600"], [oct(p.stat().st_mode) for p in (out, text)]

@check("ours")
def the_short_texts_hold_one_project_only():
    """A Codex session names its folder in a few records, and the ones between belong to the last folder named."""
    home = WORK / "h42"; out = WORK / "short2" / "texts"; day = datetime.date.today().isoformat()
    at = lambda folder: {"type": "turn_context", "payload": {"cwd": folder}}; said = lambda text, when=f"{day}T10:00:00Z": {"type": "event_msg", "timestamp": when, "payload": {"type": "user_message", "message": text}}
    raw(home, "codex", "c1", {"type": "session_meta", "payload": {"id": "c1", "cwd": "/w/a", "source": "cli"}}, said("the oysters"), at("/w/b"), said("the walrus"), at("/w/a"), said("the carpenter"))
    raw(home, "codex", "c2", {"type": "session_meta", "payload": {"id": "c2", "cwd": "/w/a", "source": "cli"}}, said("the sun", "2099/../../../x"))
    done = subprocess.run([sys.executable, "-B", ROOT / "skills/friction/shorten.py", "/w/a", "3", out, "--home", home], capture_output=True, text=True, timeout=60); assert done.returncode == 0, done.stderr
    texts = [p.read_text() for p in out.iterdir()]; assert len(texts) == 2 and [p for p in (WORK / "short2").rglob("*.txt") if p.parent != out] == [], list(WORK.rglob("*.txt"))
    assert all(w in "".join(texts) for w in ("oysters", "carpenter", "the sun")) and "walrus" not in "".join(texts), texts

@check("ours")
def mistakes_are_told_in_a_sentence():
    for args in (["--zz"], ["show"], ["show", "nosuch"], ["find", "x", "--limit", "many"]):
        done = run(*args, ok=False); assert done.returncode == 1 and done.stderr.startswith("sessions: ") and done.stderr.count("\n") == 1 and "panicked" not in done.stderr, done
    empty = WORK / "nobody"; empty.mkdir(); assert ask("find", "x", home=empty, index=WORK / "nobody.db")["found"] == 0
    # Without any session it says where it looked, on stderr. With --json, or when only the word is nowhere, it doesn't.
    for args in (("find", "x"), ("usage",)): done = run(*args, home=empty, index=WORK / "nobody.db"); assert done.stderr.count("\n") == 1 and all(str(empty / name) in done.stderr for name in (".claude", ".codex", ".copilot")), done
    assert run("find", "x", "--json", home=empty, index=WORK / "nobody.db").stderr == ""; done = run("find", "nosuchwordanywhere"); assert (done.stdout, done.stderr) == ("0 sessions\n", ""), done
    v = view(home=empty, index=WORK / "nobody.db"); v.until("nothing found")
    for k in ("x", "\r", ESC, "\t", "\t", "\t", "\x13", "\x0f", ESC + "[C"): v.key(k)
    assert v.end() == 0

def main():
    names = sys.argv[2:]; bad = 0; skipped = 0; sources = collections.Counter(); subprocess.run([sys.executable, "-B", HERE / "archive.py", HOME, "0.03", "7"], check=True); run("index")
    try:
        for name, source, f in CHECKS:
            if names and not any(n in name for n in names): continue
            began = time.time()
            try: f(); print(f"ok    {name}  ({source}, {time.time() - began:.1f} s)", flush=True); sources[source] += 1
            except NotHere as e: skipped += 1; print(f"SKIP  {name}  ({source}): it needs {e}, not found here", flush=True)
            except Exception: bad += 1; print(f"FAIL  {name}  ({source})\n{chr(10).join(line.rstrip(" │") for line in traceback.format_exc().splitlines() if line.strip(" │^~"))[-4000:]}", flush=True)
    finally: shutil.rmtree(WORK, ignore_errors=True)
    print(f"{sum(sources.values())} of {sum(sources.values()) + bad} checks of the viewer passed{f', {skipped} skipped' if skipped else ''}\nby source of the expected answer: " + ", ".join(f"{k} {v}" for k, v in sorted(sources.items()))); sys.exit(bool(bad))
if __name__ == "__main__": main()
