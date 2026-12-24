"""Nothing leaves: no network, no file written, no text of a message printed."""
import json
import socket
import subprocess
import sys
import unittest

from helper import (CODEX, COPILOT, P, PROFILE, ROOT, answer, asked, begun, command, count, ended, entry, event, home, meta, opened, published, queued, record, result, rows,
                    source, start, told, typed, used)

COMMANDS = ("sessions", "calls", "refusals", "tokens", "waiting", "groups", "report", "compare")
JANUARY = ("--since", "2026-01-01", "--until", "2026-01-31")
AUTUMN = ("--since", "2026-09-01", "--until", "2026-11-30")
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


def all_agents():
    """A session of each agent with marker text in every field that can hold text. Each has a call, a refusal and tokens."""
    text, words = {"content": MARK, "detailedContent": MARK}, {"command": MARK, "description": MARK, "path": f"/work/shop/{MARK}.py"}
    copilot = [opened("one", "12:00"), event("user.message", "12:00", content=MARK, transformedContent=MARK, attachments=[{"path": MARK}]),
               event("assistant.message", "12:01", content=MARK, reasoningText=MARK, toolRequests=[{"toolCallId": "c1", "name": "bash", "arguments": words}]),
               begun("c1", "12:01", "bash", arguments=words, toolTitle=MARK), ended("c1", "12:02", code=1, result=text),
               begun("c2", "12:01", MARK + " x", arguments=MARK), ended("c2", "12:02", success=False, error={"code": "failure", "message": MARK}),
               event("subagent.started", "12:03", MARK.lower().replace("zebra", "agent"), toolCallId="c1", agentName=MARK, agentDescription=MARK, agentDisplayName=MARK),
               event("permission.requested", "12:03", requestId="r", permissionRequest={"intention": MARK, "fullCommandText": MARK}, promptRequest=MARK),
               event("permission.completed", "12:03", requestId="r", result={"kind": "denied-interactively-by-user", "feedback": MARK}),
               event("permission.completed", "12:03", requestId="r", result={"kind": "denied-" + MARK}),
               event("session.title_changed", "12:04", title=MARK), event("abort", "12:04", reason=MARK), used("12:05", (1, 2, 3, 4)),
               event("session.usage_record", "12:05", usage=MARK), event("tool.execution_start", "12:05", toolCallId={MARK: MARK}, toolName=MARK),
               begun("c3", "12:05", arguments={"command": f"sleep 5; echo {MARK}"}), ended("c3", "12:06"), event("user.message", "12:06", content=f"no, {MARK}"),
               event("session.shutdown", "12:06", modelMetrics={MARK: MARK}, errorReason=MARK), f'{{"type":"{MARK}\n'.encode(), f'"{MARK}"\n'.encode()]
    codex = [meta("a", "12:00"), entry("response_item", "12:00", type="message", role="user", content=[{"type": "input_text", "text": MARK}]),
             entry("turn_context", "12:00", cwd="/work/shop", summary=MARK, user_instructions=MARK), asked("k1", "12:01", input=MARK), told("k1", "12:02", f"Script failed {MARK}"),
             asked("k2", "12:01", MARK + " x", "function_call", arguments=MARK), told("k2", "12:02", MARK, "function_call_output"),
             command("exec-1", "12:01", "failed", 1, MARK), command("exec-2", "12:01", "declined", -1, f"rejected by user {MARK}"), command("exec-3", "12:01", MARK, 1, MARK),
             entry("event_msg", "12:03", type="item_completed", item={"type": "UserMessage", "id": "i", "content": [{"text": MARK}]}),
             entry("event_msg", "12:03", type="turn_aborted", reason=MARK), count("12:04", (1, 2, 0, 3), (1, 2, 0, 3)),
             entry("event_msg", "12:04", type="token_count", info=MARK), entry("compacted", "12:05", message=MARK, replacement_history=[MARK]),
             entry("turn_context", "12:05", cwd={MARK: MARK}), {**asked("k3", "12:05"), "timestamp": MARK}, f'{{"type":"{MARK}\n'.encode(), MARK.encode()]
    # Before the broken lines at the end: the last one has no line break.
    codex[-2:-2] = [command("exec-4", "12:06", run=f"sleep 5; echo {MARK}"), entry("event_msg", "12:07", type="item_completed", item={"type": "UserMessage", "id": "i2", "content": [{"text": f"no, {MARK}"}]})]
    claude = [answer("12:00", (1, 2, 3, 4), [("t1", "Bash")]), result("t1", "12:01", MARK, error=True, denial="user-rejected"),
              answer("12:02", calls=[("t2", "Bash", {"command": f"sleep 5; echo {MARK}"})]), result("t2", "12:03", MARK), typed(MARK, "12:04"), queued(f"no, {MARK}", "12:05")]
    return {P + "s1.jsonl": claude, COPILOT + "one/events.jsonl": copilot, CODEX + "a.jsonl": codex}


def agents(rows):
    return {agent for row in rows for agent in row.get("agents") or [row["agent"]]}


def ask(command, period):
    """The command over this period. compare gets it on both sides, so each holds all sessions."""
    span = f"{period[1]}..{period[3]}"
    return [command, "--before", span, "--after", span] if command == "compare" else [command, *period]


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
                    args = [*ask(command, AUTUMN), *shape]
                    outside, inside = start(folder, *args), start(folder, *args, inside=True)
                    self.assertEqual((inside.returncode, inside.stdout, inside.stderr), (0, outside.stdout, ""))
                    # The published sessions hold refusals in words only, and by ADR-001 these count.
                    self.assertNotIn("nothing found", outside.stdout)
                    self.assertIn("claude", outside.stdout) if command != "compare" and (command != "sessions" or shape) else None

    @source("os")
    def test_the_output_for_all_agents_is_the_same_inside(self):
        with home(all_agents()) as folder:
            for command in COMMANDS:
                args = [*ask(command, JANUARY), "--json"]
                outside, inside = start(folder, *args), start(folder, *args, inside=True)
                self.assertEqual((inside.returncode, inside.stdout, inside.stderr), (0, outside.stdout, ""))
                said = json.loads(inside.stdout)
                # report has the rows of each command under its name. A row of compare names no agent.
                self.assertGreater(len(said["calls" if command == "report" else "rows"]), 0, command)
                if command != "compare":
                    self.assertEqual(agents(said["calls" if command == "report" else "rows"]), {"claude", "copilot", "codex"}, command)
            for name in [row["id"] for row in rows(folder, "groups")]:
                args = ["show", name, "--text", *JANUARY]
                outside, inside = start(folder, *args), start(folder, *args, inside=True)
                self.assertEqual((inside.returncode, inside.stdout, inside.stderr), (0, outside.stdout, ""))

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
        # A path is a target, and targets are shown. So groups, report and compare see a session whose paths are clean.
        self.look(f"/work/shop/{MARK}.py", [name for name in COMMANDS if name not in ("groups", "report", "compare")])
        self.look("/work/shop/a.py", ["groups", "report", "compare"])

    def look(self, path, commands):
        call = {"command": f"echo {MARK}", "description": MARK, "file_path": path, "content": MARK}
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
                for command in commands:
                    for shape in ([], ["--json"]):
                        done = start(folder, *ask(command, JANUARY), *shape)
                        self.assertEqual((done.returncode, done.stderr), (0, ""))
                        self.assertNotIn(MARK, done.stdout)
                        self.assertNotIn("ZEBRA", done.stdout)
                        self.assertIn("claude" if command != "compare" else "shop/a.py", done.stdout) if command != "sessions" or shape else None


    @source("ours")
    def test_no_output_holds_text_of_the_other_agents(self):
        with home(all_agents()) as folder:
            for command in COMMANDS:
                for shape in ([], ["--json"]):
                    done = start(folder, *ask(command, JANUARY), *shape)
                    self.assertEqual((done.returncode, done.stderr), (0, ""))
                    self.assertNotIn("ZEBRA", done.stdout)
                    for agent in ("claude", "copilot", "codex") if command != "compare" else ["exec"]:
                        self.assertIn(agent, done.stdout)

    @source("ours")
    def test_only_show_with_text_prints_text(self):
        with home(all_agents()) as folder:
            names = [row["id"] for row in rows(folder, "groups")]
            for shape in ([], ["--json"]):
                quiet, loud = start(folder, "show", *names, *JANUARY, *shape), start(folder, "show", *names, "--text", *JANUARY, *shape)
                self.assertEqual((quiet.returncode, quiet.stderr, loud.returncode, loud.stderr), (0, "", 0, ""))
                self.assertNotIn("ZEBRA", quiet.stdout)
                self.assertIn(MARK, loud.stdout)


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
