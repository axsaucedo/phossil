"""check.py PROGRAM [NAME...] : drives the real program from outside, on made-up sessions, and compares with who knows better.
Each check says who that is: program (another program, run live), files (the session files themselves, read here), os (what the system says), ours (our own rule)."""
import base64, collections, glob, hashlib, json, os, pathlib, random, re, shutil, signal, sqlite3, subprocess, sys, tempfile, termios, time, traceback
HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent.parent; sys.path.insert(0, str(HERE)); sys.dont_write_bytecode = True
from pane import Pane
PROGRAM = os.path.abspath(sys.argv[1]); WORK = pathlib.Path(tempfile.mkdtemp(prefix="check-", dir=ROOT / "tmp")); HOME = WORK / "home"; INDEX = WORK / "index.db"
CHECKS = []; ESC = chr(27)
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
    assert ids("is:failed") == ["1111"]; assert ids("fox a:codex") == []; assert ids("d:1") == ["1111", "2222", "3333"]; assert ids("*") == ids(""); assert ids("(fox AND NOT NEAR zebra") == []

@check("ours")
def typing_narrows_the_list_and_enter_stands_at_the_place():
    v = view(); v.until("mossgate").key("heliotrop"); v.until(lambda s: re.search(r"\b[1-9] sessions, \d+ ms", s)); shown = int(re.search(r"(\d+) sessions,", v.screen())[1])
    assert shown == ask("find", "heliotrope")["found"], v.screen()
    v.key("\r"); v.until("esc back").until("heliotrope"); assert v.end() == 0

@check("files")
def what_a_call_printed_is_shown_whole():
    home = WORK / "h4"; lines = [f"line {n} of the output" for n in range(300)]; claude("dddd1111", "go", ("call", "t1", "make long"), ("back", "t1", "\n".join(lines)), home=home)
    out = run("show", "dddd", "--call", "2", home=home, index=WORK / "h4.db").stdout; assert out.splitlines()[1:] == lines
    v = view(home=home, index=WORK / "h4.db"); v.until("1 sessions").key("\r"); v.until("make long").key("/"); v.key("line 250"); v.key("\r"); v.until("line 250 of the output"); v.end()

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
    home = WORK / "h8"; index = WORK / "h8.db"; claude("aaaa8888", "at first", home=home); one, two = view(home=home, index=index), view(home=home, index=index); one.until("at first"); two.until("at first")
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
    for how in ("\x03", ESC, signal.SIGTERM, signal.SIGHUP):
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
    claude("aaaa1111b", *rows, ("say", "All done."), "two", "\n".join(f"long {n}" for n in range(60)), home=home); v = view(home=home, index=WORK / "h11.db"); v.until("1 sessions").key("\r"); v.until("8 calls").until("1 failed"); assert "step 3" not in v.screen()
    v.key("f"); v.until("step 5").until("out 5"); v.key("n"); v.until("two"); v.key("n"); v.until("long 3").key(ESC + "[F"); v.until("more lines"); v.key("p"); v.key("n"); v.key("\r"); v.key(ESC + "[F"); v.until("long 59"); v.key("g"); v.until("one"); v.key("q"); v.until("search all"); v.end()

@check("ours")
def clicks_and_the_wheel():
    v = view(); v.until("mossgate").settle(0.5); second = v.line(4); v.key(ESC + "[<0;20;4M"); v.settle(); v.key(ESC + "[<0;20;4M"); v.until("esc back"); assert v.line(3)[4:20].strip() in second, (v.line(3), second)
    v.key(ESC + "[<65;20;10M"); v.key(ESC + "[<0;18;1M"); v.until("when you write"); v.key(ESC + "[<0;28;1M"); v.until("list prices"); v.end()

@check("ours")
def helpers_runs_and_stars():
    helper = glob.glob(f"{HOME}/.claude/projects/*/*/subagents/*.jsonl")[0]; parent = helper.split("/")[-3]
    assert ask("show", os.path.basename(helper)[:-6])["helper_of"] == parent; assert all(s["helper_of"] for s in ask("find", "is:helper", "--limit", "9999")["sessions"]); assert not any(s["helper_of"] for s in ask("find", "", "--limit", "9999")["sessions"])
    v = view(); v.until("mossgate").key("\x13"); v.until("★"); v.key("is:starred"); v.until(lambda s: re.search(r" 1 sessions", s)); v.end()
    v = view("is:starred"); v.until(lambda s: re.search(r" 1 sessions", s)); v.key("\x13"); v.key("x"); v.key(chr(127)); v.until("nothing found"); v.end()

# ---- its place in the world

@check("os")
def it_opens_no_connection_and_writes_only_its_index():
    shape = lambda: {p: (hashlib.sha1(open(p, "rb").read()).hexdigest(), os.stat(p).st_mtime_ns) for p in everything().values()}
    before = shape(); folder = WORK / "only"; folder.mkdir(); profile = WORK / "no.sb"; profile.write_text(f'(version 1)(allow default)(deny network*)(deny file-write*)(allow file-write* (subpath "{folder.resolve()}") (subpath "/dev"))')
    done = subprocess.run(["/usr/bin/sandbox-exec", "-f", profile, PROGRAM, "index", "--home", str(HOME), "--index", str(folder / "i.db"), "--no-ph"], capture_output=True, text=True, timeout=120); assert done.returncode == 0, done.stderr
    assert shape() == before; assert oct((folder / "i.db").stat().st_mode & 0o777) == "0o600"

@check("program")
def live_panes_of_ph_and_the_way_there():
    """A ph of our own, in a folder of its own, with fake agents. The owner's ph is never spoken to."""
    real = shutil.which("ph"); work = pathlib.Path(tempfile.mkdtemp(prefix="p", dir=ROOT / "tmp")); daemon = None
    try:
        for d in ("h/.ph", "conf/sessions"): (work / d).mkdir(parents=True)
        subprocess.run(["/usr/bin/clang", "-O1", "-o", work / "claude", HERE / "fake_claude.c"], check=True); env = {"HOME": f"{work}/h", "PATH": "/usr/bin:/bin", "SHELL": "/bin/sh", "TMPDIR": str(work), "LANG": "en_US.UTF-8", "TERM": "xterm-256color", "PH_DIR": f"{work}/h/.ph", "CLAUDE_CONFIG_DIR": f"{work}/conf"}
        # A socket's path has room for 104 letters, so a short link stands for the folder.
        link = pathlib.Path(tempfile.mkdtemp(prefix="ph")) / "w"; link.symlink_to(work); env["PH_SOCK"] = f"{link}/s"
        (work / "ph").write_text("#!/bin/sh\nexec /usr/bin/env -i " + " ".join(f"{k}='{v}'" for k, v in env.items()) + f" {real} \"$@\"\n"); (work / "ph").chmod(0o755); ph = lambda *a: subprocess.run([work / "ph", *a], capture_output=True, text=True, timeout=90).stdout
        ids = [s["id"] for s in ask("find", "a:claude", "--limit", "6")["sessions"]][3:5]; daemon = subprocess.Popen([real, "daemon", env["PH_SOCK"], f"{work}/h/.ph/layout.json", f"{work}/h/.ph/log.jsonl"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); time.sleep(1.5)
        say = base64.b64encode(b"May I delete the old backup?").decode(); ph("new", "--", str(work / "claude"), ids[0], "blocked", "question", say); ph("new", "--", str(work / "claude"), ids[1], "working")
        v = view(ph=str(work / "ph")); v.until("waits for you", 60).until("May I delete the old backup?"); assert "●" in v.line(3), v.screen(); v.key("\x0f"); v.until("went to p1"); assert [p["pane"] for p in json.loads(ph("ls", "--json")) if p["focused"]] == ["p1"]
        v.key("is:live"); v.until(lambda s: " 2 sessions" in s); v.end()
    finally:
        if daemon: daemon.terminate(); daemon.wait(10)
        shutil.rmtree(work, ignore_errors=True)

@check("ours")
def mistakes_are_told_in_a_sentence():
    for args in (["--zz"], ["show"], ["show", "nosuch"], ["find", "x", "--limit", "many"]):
        done = run(*args, ok=False); assert done.returncode == 1 and done.stderr.startswith("sessions: ") and done.stderr.count("\n") == 1 and "panicked" not in done.stderr, done
    empty = WORK / "nobody"; empty.mkdir(); assert ask("find", "x", home=empty, index=WORK / "nobody.db")["found"] == 0; v = view(home=empty, index=WORK / "nobody.db"); v.until("nothing found")
    for k in ("x", "\r", ESC, "\t", "\t", "\t", "\x13", "\x0f", ESC + "[C"): v.key(k)
    assert v.end() == 0

def main():
    names = sys.argv[2:]; bad = 0; sources = collections.Counter(); subprocess.run([sys.executable, "-B", HERE / "archive.py", HOME, "0.03", "7"], check=True); run("index")
    try:
        for name, source, f in CHECKS:
            if names and not any(n in name for n in names): continue
            began = time.time()
            try: f(); print(f"ok    {name}  ({source}, {time.time() - began:.1f} s)", flush=True); sources[source] += 1
            except Exception: bad += 1; print(f"FAIL  {name}  ({source})\n{chr(10).join(line.rstrip(" │") for line in traceback.format_exc().splitlines() if line.strip(" │^~"))[-4000:]}", flush=True)
    finally: shutil.rmtree(WORK, ignore_errors=True)
    print(f"{sum(sources.values())} of {sum(sources.values()) + bad} checks of the viewer passed\nby source of the expected answer: " + ", ".join(f"{k} {v}" for k, v in sorted(sources.items()))); sys.exit(bool(bad))
if __name__ == "__main__": main()
