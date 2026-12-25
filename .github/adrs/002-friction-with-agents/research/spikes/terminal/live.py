"""live.py WORK HOME DB : a ph of our own, with three fake agents that carry the ids of made-up sessions. It writes WORK/ph, a command that talks to it, and ends with its parent.
The owner's ph is never spoken to: socket, folder and home are all in WORK."""
import base64, os, pathlib, signal, subprocess, sys, time
import duckdb
work, home, db = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]; real = "~/.local/bin/ph"
for d in ("h", "conf/sessions"): (work / d).mkdir(parents=True, exist_ok=True)
subprocess.run(["/usr/bin/clang", "-O1", "-o", work / "claude", pathlib.Path(__file__).with_name("fake_claude.c")], check=True)
env = {"HOME": str(work / "h"), "PATH": "/usr/bin:/bin", "SHELL": "/bin/sh", "TMPDIR": str(work), "LANG": "en_US.UTF-8", "TERM": "xterm-256color", "PH_SOCK": str(work / "s"), "PH_DIR": str(work / "h/.ph"), "CLAUDE_CONFIG_DIR": str(work / "conf")}
(work / "h/.ph").mkdir(exist_ok=True); (work / "s").unlink(missing_ok=True)
(work / "ph").write_text("#!/bin/sh\nexec /usr/bin/env -i " + " ".join(f"{k}='{v}'" for k, v in env.items()) + f" {real} \"$@\"\n"); (work / "ph").chmod(0o755)
ids = [r[0] for r in duckdb.connect(db, read_only=True).execute("select sid from sessions where agent='claude' and not helper and calls between 20 and 400 order by b desc limit 3").fetchall()]
daemon = subprocess.Popen([real, "daemon", env["PH_SOCK"], env["PH_DIR"] + "/layout.json", env["PH_DIR"] + "/log.jsonl"], env=env, cwd=work, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
def end(*_): daemon.terminate(); daemon.wait(5); sys.exit(0)
signal.signal(signal.SIGTERM, end); signal.signal(signal.SIGINT, end); time.sleep(1.2)
say = lambda s: base64.b64encode(s.encode()).decode()
for sid, state in zip(ids, (["blocked", "question", say("May I delete the old backup? It is from before the move.")], ["working"], ["done"])):
    subprocess.run([work / "ph", "new", "--", str(work / "claude"), sid, *state], stdout=subprocess.DEVNULL)
print("live", flush=True); parent = os.getppid()
while os.getppid() == parent: time.sleep(.5)
end()
