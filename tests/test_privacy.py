"""Nothing leaves: no network, no file written, no text of a message printed."""
import json
import socket
import subprocess
import sys
import unittest

from helper import P, PROFILE, ROOT, answer, home, published, record, result, source, start, typed

COMMANDS = ("sessions", "calls", "refusals", "tokens")
MARK = "ZEBRA-7731"
TRY = """
import socket, sys
for name, act in (("connect", lambda: socket.create_connection(("127.0.0.1", int(sys.argv[1])), 5)), ("write", lambda: open(sys.argv[2], "w"))):
    try:
        act().close()
        print(name, "works")
    except PermissionError:
        print(name, "refused")
"""


class Sandbox(unittest.TestCase):
    @source("os")
    def test_the_sandbox_refuses_the_network_and_writes(self):
        with home() as folder, socket.create_server(("127.0.0.1", 0)) as server:
            command = [sys.executable, "-B", "-c", TRY, str(server.getsockname()[1]), str(folder / "new")]
            outside = subprocess.run(command, capture_output=True, text=True, timeout=120)
            self.assertEqual(outside.stdout, "connect works\nwrite works\n")
            (folder / "new").unlink()
            inside = subprocess.run(["/usr/bin/sandbox-exec", "-f", PROFILE, *command], capture_output=True, text=True, timeout=120)
            self.assertEqual(inside.stdout, "connect refused\nwrite refused\n")
            self.assertFalse((folder / "new").exists())

    @source("os")
    def test_the_output_is_the_same_inside(self):
        with published() as folder:
            for command in COMMANDS:
                for shape in ([], ["--json"]):
                    args = [command, "--since", "2026-09-01", "--until", "2026-11-30", *shape]
                    outside, inside = start(folder, *args), start(folder, *args, inside=True)
                    self.assertEqual((inside.returncode, inside.stdout, inside.stderr), (0, outside.stdout, ""))
                    # The published sessions hold no refusal that the agent marked as one.
                    self.assertEqual("nothing found" in outside.stdout, command == "refusals" and not shape)

    @source("os")
    def test_make_run_works_and_is_inside(self):
        with home({P + "s1.jsonl": [answer("12:00", calls=[("t1", "Bash")])]}) as folder:
            args = f"calls --since 2026-01-01 --until 2026-01-31 --json --home {folder}"
            done = subprocess.run(["/usr/bin/make", "-s", "run", "ARGS=" + args], cwd=ROOT, capture_output=True, text=True, timeout=120)
            self.assertEqual(json.loads(done.stdout)["rows"][0]["calls"], 1)
            shown = subprocess.run(["/usr/bin/make", "-n", "run", "ARGS=" + args], cwd=ROOT, capture_output=True, text=True, timeout=120).stdout
            self.assertIn("sandbox-exec -f friction.sb", shown)


class Marker(unittest.TestCase):
    @source("ours")
    def test_no_output_holds_text_of_a_session(self):
        call = {"command": f"echo {MARK}", "description": MARK, "file_path": f"/work/shop/{MARK}.py", "content": MARK}
        first = answer("12:01", (1, 2, 3, 4), [("t1", "Bash", call), ("t2", "Edit", call), ("t3", "Bash", call), ("t4", "Bash", call)], gitBranch=MARK, slug=MARK)
        first["message"]["content"] += [{"type": "text", "text": MARK}, {"type": "thinking", "thinking": MARK, "signature": MARK}]
        lines = [{"type": "summary", "summary": MARK, "leafUuid": "u0"}, {"type": "custom-title", "customTitle": MARK, "sessionId": "s1"},
                 typed(MARK, "12:00"), record("user", [{"type": "text", "text": MARK}], "12:00"), first,
                 result("t1", "12:02", f"Exit code 1\n{MARK}", error=True, toolUseResult={"stdout": MARK, "stderr": MARK}),
                 result("t2", "12:02", [{"type": "text", "text": MARK}], error=True, denial="user-rejected"),
                 result("t3", "12:02", f"This call has not run {MARK}", error=True, toolUseResult=f"Error: {MARK}"),
                 result("t4", "12:02", MARK, error=True, denial=MARK),
                 {"type": "attachment", "uuid": "a1", "timestamp": "2026-01-10T12:03:00.000Z", "attachment": {"type": "queued_command", "prompt": MARK, "origin": {"kind": "human"}}},
                 {"type": "queue-operation", "operation": "enqueue", "timestamp": "2026-01-10T12:03:00.000Z", "content": MARK},
                 {"type": "system", "subtype": "local_command", "content": MARK, "timestamp": "2026-01-10T12:03:00.000Z"},
                 # Records that can't be read, each in another way. An error message would quote some of them.
                 f'{{"type":"user","message":"{MARK}\n'.encode(), f"{MARK}\n".encode(), f'"{MARK}"\n'.encode(), b"\xff" + MARK.encode() + b"\n",
                 {**typed(MARK, "12:04"), "timestamp": MARK}, {**typed(MARK, "12:04"), "message": MARK}, {**typed(MARK, "12:04"), "cwd": {MARK: MARK}},
                 {**answer("12:05"), "message": {"id": "m", "content": [], "usage": {"input_tokens": MARK}}},
                 {**answer("12:05"), "message": {"id": [MARK], "content": MARK, "usage": MARK}},
                 answer("12:06", calls=[("t5", MARK + " " + MARK)]), answer("12:06", calls=[("t6", {MARK: MARK})]), f'{{"type":"user","{MARK}'.encode()]
        with home({P + "s1.jsonl": lines, P + "s1/subagents/agent-a.jsonl": [answer("12:07", isSidechain=True)]}) as folder:
            meta = folder / ".claude/projects" / P / "s1/subagents/agent-a.meta.json"
            for words in (json.dumps({"description": MARK, "name": MARK, "toolUseId": "t1"}), MARK, json.dumps([MARK])):
                meta.write_text(words)
                for command in COMMANDS:
                    for shape in ([], ["--json"]):
                        done = start(folder, command, "--since", "2026-01-01", "--until", "2026-01-31", *shape)
                        self.assertEqual((done.returncode, done.stderr), (0, ""))
                        self.assertNotIn(MARK, done.stdout)
                        self.assertNotIn("ZEBRA", done.stdout)
                        self.assertIn("claude", done.stdout) if command != "sessions" or shape else None


class Lint(unittest.TestCase):
    @source("ours")
    def test_lint_refuses_what_forbidden_md_names(self):
        with home() as folder:
            def lint(text):
                (folder / "a.py").write_text(text)
                return subprocess.run([sys.executable, "-B", ROOT / "tests/lint.py", folder], capture_output=True, text=True, timeout=120)
            self.assertEqual(lint("import json\nimport os.path\nfrom friction import tables\nimport re\nre.compile('a')\n").returncode, 0)
            for bad in ("import socket", "import urllib.request", "def f():\n    from subprocess import run", "import numpy", "import os\nos.system('ls')",
                        "import os as o\no.popen('ls')", "from os import execv", "import os\nos.posix_spawn", "eval('1')", "x = exec", "compile('1', '', 'eval')",
                        "__import__('socket')", "import importlib", "import os\nos.fork()", "import json as os\nimport os as j\nj.spawnl"):
                done = lint(bad)
                self.assertEqual(done.returncode, 1, bad)
                self.assertIn("a.py:", done.stdout)
