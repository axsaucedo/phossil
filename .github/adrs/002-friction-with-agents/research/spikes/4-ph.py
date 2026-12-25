import json, os, subprocess, sys, time, pathlib
# Five fake agents in a ph daemon of our own. What does ph say of each, live and in its log?
T = "tmp/trials"; D = T + "/homes/ph4/.ph"; S = T + "/ph4/s"; PH = "~/.local/bin/ph"
E = {"HOME": T + "/homes/ph4", "PATH": "/usr/bin:/bin", "SHELL": "/bin/sh", "TMPDIR": T + "/tmp", "LANG": "en_US.UTF-8", "TERM": "xterm-256color", "PH_SOCK": S, "PH_DIR": D}
box = ["/usr/bin/sandbox-exec", "-f", T + "/run.sb"]
def ph(*a):
    r = subprocess.run([*box, PH, *a], env=E, cwd=T, capture_output=True, text=True, timeout=20); return (r.stdout + r.stderr).strip()
d = subprocess.Popen([*box, PH, "daemon", S, D + "/layout.json", D + "/log.jsonl"], env=E, cwd=T, stdout=open(T + "/ph4/daemon.log", "w"), stderr=subprocess.STDOUT)
try:
    time.sleep(1.5); names = {}
    for k in ("asks", "hangs", "ends", "quits", "deaf"):
        names[ph("new", "-n", k, "--", "~/.pyenv/versions/3.13.6/bin/python3", T + "/spike4/agent.py", k)] = k
    print("opened", names); time.sleep(3)
    print("send", ph("send", "deaf", "please stop and commit first", "--enter"))
    for wait in (2, int(sys.argv[1])):
        time.sleep(wait); print(f"--- ph ls after {wait} s more")
        for p in json.loads(ph("ls", "--json")): print(json.dumps(p))
    print("--- notify log"); print(ph("notify", "log", "--json"))
    print("--- log.jsonl"); print(pathlib.Path(D + "/log.jsonl").read_text())
finally:
    d.terminate(); d.wait(5)
    print("daemon ended", d.returncode)
