"""Holdout checks: a person's work with friction, on made-up sessions. Run with `make holdout`."""
import collections
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from sessions import FOLDER, SHELL, Home, new_id

HERE = pathlib.Path(__file__).resolve().parents[2]
ROOT = pathlib.Path(os.environ.get("FRICTION_ROOT") or HERE).resolve()
AGENTS = ("claude", "copilot", "codex")
NOVEMBER = ("--since", "2026-11-01", "--until", "2026-11-30")
TABLES = ("sessions", "calls", "refusals", "waiting", "tokens", "groups")
SANDBOX = "(version 1)(allow default)(deny network*)(deny file-write*)"
MARK = "ZQXMARKZQX"


def check(label, *intents):
    """Where the expected answer comes from (ADR-002), and the version 1 intents covered."""
    def mark(function):
        function.label, function.intents = label, intents
        return function
    return mark


class Checks(unittest.TestCase):
    maxDiff = 2000

    def setUp(self):
        (HERE / "tmp").mkdir(exist_ok=True)
        self.folder = pathlib.Path(tempfile.mkdtemp(prefix="holdout-", dir=HERE / "tmp"))
        self.addCleanup(shutil.rmtree, self.folder)
        self.empty = self.folder / "empty"
        self.empty.mkdir()
        self.home = Home(str(self.folder / "home"))

    # Tools.

    def start(self, command, **env):
        # A made-up home and a fixed time zone, so that no real session can be read by mistake.
        env = {"PATH": os.environ["PATH"], "HOME": str(self.empty), "TZ": "Europe/Berlin", "LANG": "en_US.UTF-8", **env}
        try:
            return subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=300)
        except FileNotFoundError:
            self.fail("%s is not installed" % command[0])

    def friction(self, *args, exit=0, sandbox=False, period=NOVEMBER):
        command = [sys.executable, "-B", "-m", "friction", *args, "--home", self.home.folder, *period]
        if sandbox:
            command = ["sandbox-exec", "-p", SANDBOX, *command]
        done = self.start(command, PYTHONPATH=str(ROOT / "src"))
        if "No module named friction" in done.stderr:
            self.fail("the program is missing: no friction package in %s/src" % ROOT)
        self.assertEqual(done.returncode, exit, "exit code of friction %s\n%s" % (" ".join(args), done.stderr[-600:]))
        # Text of a session must not leave by the error stream either.
        self.assertNotIn(MARK, done.stderr, "error output of friction %s" % args[0])
        return done.stdout

    def ask(self, *args, **more):
        answer = json.loads(self.friction(*args, "--json", **more))
        self.assertLessEqual({"period", "rows", "notes"}, set(answer), "keys of the JSON of %s" % args[0])
        return answer["rows"]

    def planted(self, want, got, what):
        """The made-up files are proved before the program is asked."""
        self.assertEqual(want, got, "the made-up files are wrong: " + what)

    def signals(self, rows, name):
        return sum(row["signals"].get(name, 0) for row in rows)

    def group(self, rows, kind, target):
        found = [row for row in rows if (row["kind"], row["target"]) == (kind, target)]
        self.assertEqual(len(found), 1, "one group %s %s" % (kind, target))
        return found[0]

    # The checks.

    @check("ours", 1)
    def test_sessions(self):
        want = collections.Counter()
        for agent in AGENTS:
            for cwd, project in (("/work/shop", "shop"), ("/work/shop/.github/worktrees/fix-tax", "shop"),
                                 ("/work/shop/.claude/worktrees/try", "shop"), ("/work/café", "café")):
                session = self.home.session(agent, cwd=cwd)
                session.say("Please look at the build")
                launch = session.call("Agent" if agent == "claude" else "task" if agent == "copilot" else "spawn_agent", {"prompt": "look"})
                want[agent, project] += 1
                if cwd == "/work/shop":
                    child = self.home.session(agent, cwd=cwd, parent=session, launched_by=launch)
                    child.run("make build")
                    child.run("make test")
            self.home.session(agent, at="2026-09-01T09:00:00").run("make old")
        self.home.save()
        files = [p for p in pathlib.Path(self.home.folder).rglob("*.jsonl") if "subagents" not in str(p)]
        self.planted(3 * 5 + 1, len(files), "session files, the Codex child included")

        rows = self.ask("sessions")
        top = [row for row in rows if not row["parent"]]
        self.assertEqual(want, collections.Counter((row["agent"], row["project"]) for row in top), "sessions by agent and project")
        for agent in AGENTS:
            children = [row for row in rows if row["agent"] == agent and row["parent"]]
            self.assertEqual(len(children), 1, "subagents of " + agent)
            self.assertIn((agent, children[0]["parent"]), {(row["agent"], row["session"]) for row in top}, "the parent is a listed session")
            self.assertEqual(children[0]["calls"], 4 if agent == "codex" else 2, "calls of the subagent of " + agent)
        for row in rows:
            self.assertTrue(os.path.isfile(os.path.join(self.home.folder, row["file"])), "the file of a session exists")
        shop = self.ask("sessions", "--project", "shop", "--agent", "copilot")
        self.assertEqual({("copilot", "shop")}, {(row["agent"], row["project"]) for row in shop}, "one project of one agent")
        self.assertEqual(len(shop), 4)
        self.assertIn("café", self.friction("sessions"), "the page names the project")

    @check("program", 2, 3)
    def test_raw_marks(self):
        for agent in AGENTS:
            session = self.home.session(agent)
            session.say("Get the build green – bitte")
            for how in ("ok", "failed", "failed", "ok", "failed"):
                # The odd character is a line end for some readers. It is not one in JSON lines.
                session.run("make build", how, "x%sy" % chr(0x2028), **({"flag": True} if agent == "copilot" else {}))
            if agent == "claude":
                session.run("rm -r build", "flagged", "Permission denied by a rule", denial="permission-rule")
                session.run("make all", "flagged", "This call has not run, since a message came first")
        self.home.save()
        rows = None
        for agent, query, outcomes in (
                ("claude", '[inputs | .message.content? | arrays | .[] | select(.is_error == true)] | length', ("failed", "refused", "stopped", "not_run")),
                ("copilot", '[inputs | select(.data.success == false)] | length', ("failed",)),
                ("codex", '[inputs | select(.payload.item.status? == "failed")] | length', ("failed",))):
            files = [str(p) for p in pathlib.Path(self.home.folder, FOLDER[agent]).rglob("*.jsonl")]
            done = self.start(["jq", "-n", query, *files])
            self.planted((0, 5 if agent == "claude" else 3), (done.returncode, int(done.stdout or -1)), "raw marks of " + agent)
            rows = rows or self.ask("calls")
            got = sum(row[name] for row in rows if row["agent"] == agent for name in outcomes)
            self.assertEqual(int(done.stdout), got, "raw marks of %s counted by jq" % agent)

    @check("ours", 2)
    def test_failures_by_week(self):
        for agent in AGENTS:
            first = self.home.session(agent, at="2026-11-22T22:29:00")
            first.say("Fix the build 🚧")
            first.rows += ["", '{"type": "assistant", "mess', "null", "[]"]
            first.run("make build", "failed", "é" * 300000)
            # Starts on Sunday evening in Berlin and ends on Monday.
            first.at("2026-11-22T22:59:30")
            first.run("make build", "ok", seconds=90)
            first.at("2026-11-22T23:30:00")
            first.run("make build", "failed")
            if agent == "claude":
                first.run("make lint", "flagged", "<tool_use_error>This call has not run</tool_use_error>")
                first.run("make lint", "flagged", "stopped", denial="interrupted")
                first.run("make lint", "flagged", "no", denial="user-rejected")
                first.run("make lint", "open")
                outer = first.call("REPL", {"code": "run()"})
                first.run("make docs", "failed", use=(0, 0, 0, 0))
                inner = first.rows[-2]
                inner["ranByToolUseId"], inner["message"]["model"] = outer, "<synthetic>"
            if agent == "copilot":
                first.run("make lint", "failed", flag=True)
                first.run("make lint", "open")
            if agent == "codex":
                first.call("wait", {"cell_id": "1"})
                bad = new_id("call_")
                first.codex("response_item", {"type": "custom_tool_call", "status": "completed", "call_id": bad, "name": "exec", "input": "boom()"})
                first.codex("response_item", {"type": "custom_tool_call_output", "call_id": bad, "output": "Script failed\nboom"})
            # Another session starts with a call of its own, then holds a copy of the records above.
            second = self.home.session(agent, at="2026-11-23T10:00:00")
            second.run("make build", "ok")
            copies = [dict(row) for row in first.rows if isinstance(row, dict) and row["type"] not in ("session_meta", "session.start")]
            for row in copies:
                if agent == "claude":
                    row["sessionId"] = second.id
            second.rows += copies
            second.run("make build", "failed")
        self.home.save(last_newline=False)
        marks = [part for row in self.home.records(".claude") for part in (row.get("message") or {}).get("content") or []
                 if isinstance(part, dict) and part.get("is_error")]
        self.planted(6 * 2 + 1, len(marks), "flagged results of Claude Code, copies included")

        answer = json.loads(self.friction("calls", "--json"))
        names = ("calls", "ok", "failed", "refused", "stopped", "not_run", "unmarked")
        sunday, monday = "2026-11-16", "2026-11-23"
        got = {(row["agent"], row["tool"], row["week"]): tuple(row[name] for name in names) for row in answer["rows"]}
        want = {
            ("claude", "Bash", sunday): (2, 1, 1, 0, 0, 0, 0), ("claude", "Bash", monday): (8, 1, 3, 1, 1, 1, 1),
            ("claude", "REPL", monday): (1, 1, 0, 0, 0, 0, 0),
            ("copilot", "bash", sunday): (2, 1, 1, 0, 0, 0, 0), ("copilot", "bash", monday): (5, 1, 3, 0, 0, 0, 1),
            ("codex", "command", sunday): (2, 1, 1, 0, 0, 0, 0), ("codex", "command", monday): (3, 1, 2, 0, 0, 0, 0),
        }
        self.assertEqual(want, {key: got.get(key) for key in want}, "calls by agent, tool and week: " + ", ".join(names))
        self.assertEqual(got["codex", "exec", monday][2], 1, "a failed Codex script")
        late = self.ask("calls", "--agent", "claude", period=("--since", monday, "--until", "2026-11-29"))
        self.assertEqual({monday}, {row["week"] for row in late}, "the period leaves out the week before")
        notes = json.dumps(answer["notes"], ensure_ascii=False)
        self.assertIn("codex", notes.lower(), "the notes say what Codex does not mark")
        for session in self.home.sessions[::2]:
            broken = next(n for n, row in enumerate(session.rows, 1) if isinstance(row, str) and "mess" in row)
            self.assertIn(session.path, notes, "the file of a record that can't be read")
            self.assertRegex(notes, r"\b%d\b" % broken, "the line of a record that can't be read")

    @check("ours", 3)
    def test_refusals(self):
        claude = self.home.session("claude")
        for denial, times in (("permission-rule", 3), ("user-rejected", 2), ("automode-blocked", 1), ("automode-unavailable", 1), ("cancelled", 2)):
            for _ in range(times):
                claude.run("git push", "flagged", "refused", denial=denial)
                claude.run("git status")
        codex = self.home.session("codex")
        for text in ("exec command rejected by user", "rejected by configuration", "automatic approval review denied the action"):
            codex.run("git push", "declined", text)
        copilot = self.home.session("copilot")
        copilot.event("permission.requested", requestId="r1", permissionRequest={"kind": "extension-management"})
        copilot.event("permission.completed", requestId="r1", result={"kind": "denied-interactively-by-user"})
        copilot.event("permission.requested", requestId="r2", permissionRequest={"kind": "commands"})
        copilot.event("permission.completed", requestId="r2", result={"kind": "approved"})
        self.home.save()
        self.planted(9, sum("toolDenialKind" in row for row in self.home.records()), "denial kinds")

        rows = self.ask("refusals")
        got = collections.Counter()
        for row in rows:
            got[row["agent"], row["tool"], row["by"]] += row["count"]
        self.assertEqual({
            ("claude", "Bash", "rule"): 3, ("claude", "Bash", "owner"): 2, ("claude", "Bash", "classifier"): 1, ("claude", "Bash", "nobody"): 1,
            ("codex", "command", "owner"): 1, ("codex", "command", "rule"): 1, ("codex", "command", "classifier"): 1,
            ("copilot", None, "owner"): 1}, dict(got), "refusals by who said no")
        calls = self.ask("calls")
        for agent, refused in (("claude", 7), ("codex", 3)):
            self.assertEqual((refused, 0), tuple(sum(row[name] for row in calls if row["agent"] == agent) for name in ("refused", "failed")),
                             "refused calls of %s are not failures" % agent)
        groups = self.ask("groups", "--signal", "refused")
        self.assertEqual(self.signals([self.group(groups, "shell", "git push")], "refused"), 10, "both agents in one group")

    @check("ours", 4, 9)
    def test_streaks(self):
        firsts = {}
        for agent in AGENTS:
            session = self.home.session(agent)
            session.run("make test")
            firsts[agent] = session.run("make build", "failed")
            begin = len(session.rows)
            session.run("make lint", "failed")
            session.call({"claude": "Read", "copilot": "view", "codex": "view_image"}[agent], {"path": "/work/shop/a", "file_path": "/work/shop/a"})
            if agent == "claude":
                session.run("make deploy", "flagged", "no", denial="permission-rule")
            session.run("make lint", "failed")
            session.run("make lint", "failed")
            session.run("make test")
            session.run("make docs", "failed")
            session.run("make docs", "failed")
            session.run("make test")
            session.run("make docs", "failed")
            if agent == "claude":
                # Lines out of time order, as the files have them.
                session.rows[begin:] = session.rows[begin:][::-1]
        self.home.save()
        bad = sum(row["payload"].get("item", {}).get("status") == "failed" for row in self.home.records(".codex"))
        self.planted(7, bad, "failed commands of Codex")

        rows = self.ask("groups", "--signal", "streak")
        self.assertEqual(self.signals(rows, "streak"), 3, "one streak per agent")
        group = self.group(rows, "shell", "make build")
        self.assertEqual(self.signals([group], "streak"), 3, "a streak is on its first call")
        shown = [row for row in self.ask("show", group["id"]) if row["signal"] == "streak"]
        self.assertEqual(len({row["session"] for row in shown}), 3, "a session of each agent")
        for row in shown:
            line = self.home.line(row["file"], row["line"])
            self.assertTrue(any(first in line for first in firsts.values()), "the line holds the first call of the streak")

    @check("ours", 5)
    def test_waiting(self):
        claude = self.home.session("claude", at="2026-11-16T08:30:00")
        launch = claude.call("Agent", {"prompt": "build it"}, seconds=4 * 3600)
        child = self.home.session("claude", parent=claude, launched_by=launch, at="2026-11-16T09:00:00")
        child.run("sleep 7200", seconds=7200)
        child.at("2026-11-16T10:30:00")
        child.call("TaskOutput", {"task_id": "b1"}, seconds=5400)
        claude.at("2026-11-16T13:00:00")
        claude.run("until test -f done; do sleep 5; done", seconds=3600)
        claude.call("AskUserQuestion", {"questions": []}, seconds=5 * 3600)
        claude.run("sleep 36000; make build", seconds=1, fields={"run_in_background": True})
        claude.run('grep -n "sleep 5" run.sh', seconds=1800)
        beside = self.home.session("claude", at="2026-11-16T09:00:00")
        beside.run("sleep 3600", seconds=3600)
        for _ in range(3):
            beside.run("cat build.status", seconds=1)
        copilot = self.home.session("copilot")
        copilot.run("sleep 3600 && make build", seconds=7200)
        copilot.call("read_bash", {"shellId": "1"}, seconds=3600)
        copilot.call("ask_user", {"question": "which"}, seconds=5 * 3600)
        codex = self.home.session("codex")
        codex.run("sleep 3600", seconds=3600)
        codex.call("wait", {"cell_id": "1"}, seconds=3600)
        codex.call("request_user_input", {"questions": []}, seconds=3 * 3600)
        self.home.save()
        sleeps = sum("sleep" in json.dumps(row["message"]["content"]) for row in self.home.records(".claude") if row["type"] == "assistant")
        self.planted(5, sleeps, "commands of Claude Code that name sleep")

        got = {(row["agent"], row["kind"]): (row["calls"], row["hours"]) for row in self.ask("waiting")}
        for key, calls, hours in (
                (("claude", "agent"), 1, 4), (("claude", "sleep"), 2, 3), (("claude", "poll"), 1, 1.5), (("claude", "loop"), 1, 1),
                (("claude", "owner"), 1, 5), (("claude", "status"), 3, 0), (("claude", "all"), 8, 6),
                (("copilot", "sleep"), 1, 2), (("copilot", "poll"), 1, 1), (("copilot", "owner"), 1, 5), (("copilot", "all"), 2, 3),
                (("codex", "sleep"), 1, 1), (("codex", "poll"), 1, 1), (("codex", "owner"), 1, 3), (("codex", "all"), 2, 2)):
            self.assertIn(key, got, "a row for %s %s" % key)
            self.assertEqual(got[key][0], calls, "calls of %s %s" % key)
            self.assertAlmostEqual(got[key][1], hours, delta=0.06, msg="hours of %s %s" % key)
        self.assertEqual({"copilot"}, {row["agent"] for row in self.ask("waiting", "--agent", "copilot")})

    @check("ours", 6, 9)
    def test_owner_corrects(self):
        claude = self.home.session("claude")
        claude.say("No tests exist yet, please add some")
        refused = claude.run("make lint", "flagged", "refused", denial="user-rejected")
        claude.say("No, use ruff for that")
        for name in ("cart", "price"):
            claude.call("Edit", {"file_path": "/work/shop/src/%s.py" % name, "old_string": "a", "new_string": "b"})
        claude.say("I said leave cart.py alone")
        claude.run("make build")
        claude.say("wait, scratch that, it is fine as it is")
        claude.run("make build")
        claude.say("No " + "long brief " * 80)
        claude.run("make build")
        claude.say("Stop. A task ended", origin={"kind": "task-notification"})
        claude.say("No, this is a meta record", isMeta=True)
        claude.queue("don't touch the docs")
        claude.run("make build")
        claude.stop()
        claude.say("please go on with the header")
        child = self.home.session("claude", parent=claude, launched_by=refused)
        child.run("make build")
        child.say("No, that is wrong")
        robot = self.home.session("claude", entrypoint="sdk-cli")
        robot.say("Build it")
        robot.run("make build")
        robot.say("No, that is wrong")
        copilot = self.home.session("copilot")
        copilot.say("Build it")
        copilot.run("make build")
        copilot.say("Stop now", source="system")
        copilot.say("HOLD ON, that is the old branch")
        for source in ("cli", "exec"):
            codex = self.home.session("codex", source=source)
            codex.say("Build it")
            codex.run("make build")
            codex.say("Undo that change")
            if source == "cli":
                codex.run("make build")
                codex.stop()
                codex.say("go on")
        self.home.save()
        typed = [row for row in self.home.records(".claude") if row["type"] == "user" and isinstance(row["message"]["content"], str)]
        self.planted(11, len(typed), "messages in user records of Claude Code")

        for agent, counts in (("claude", (4, 1)), ("copilot", (1, 0)), ("codex", (2, 1))):
            rows = self.ask("groups", "--agent", agent)
            self.assertEqual(counts, (self.signals(rows, "corrected"), self.signals(rows, "stopped")), "corrected and stopped by the owner in " + agent)
        rows = self.ask("groups", "--signal", "corrected", "--agent", "claude")
        lint = self.group(rows, "shell", "make lint")
        self.assertEqual(self.signals([lint], "corrected"), 1, "the correction is on the call refused just before")
        lines = [self.home.line(row["file"], row["line"]) for row in self.ask("show", lint["id"]) if row["signal"] == "refused"]
        self.assertTrue(lines and all(refused in line for line in lines), "the line holds the refused call")
        edits = [row for row in rows if row["kind"] == "edit" and self.signals([row], "corrected")]
        self.assertEqual(["cart.py"], [row["target"].split("/")[-1] for row in edits], "the correction is on the file it names")

    @check("ours", 7, 9)
    def test_groups(self):
        planted = {}
        for agent, cwd, command, output in (
                ("claude", "/work/shop", "CI=1 go test ./... -run Tax | tee out.txt", "open cache: permission denied"),
                ("copilot", "/work/blog", "cd /work/blog && go test ./pkg", "dial tcp: connection refused"),
                ("codex", "/work/shop", "/usr/local/bin/go test -v ./pkg", "open cache: permission denied")):
            session = self.home.session(agent, cwd=cwd)
            session.run("git status")
            planted[agent] = session.run(command, "failed", output)
            session.run("make check | tail -5", "ok", "collected 9\nFAILED tests/test_tax.py")
            session.run("cat log.txt", "ok", "collected 9\nFAILED tests/test_tax.py")
        for _ in range(6):
            session.run("make lint", "failed", "nothing to say")
            session.run("git status")
        self.home.save()
        texts = [json.dumps(row) for row in self.home.records()]
        self.planted(3, sum("go test" in text and '"exec"' not in text for text in texts), "go test in the files")

        rows = self.ask("groups")
        go = self.group(rows, "shell", "go test")
        self.assertEqual((go["sessions"], go["events"]), (3, 3), "sessions and events of go test")
        self.assertEqual(go["signals"], {"failed": 3})
        self.assertEqual(go["causes"], {"permission": 2, "network": 1})
        self.assertEqual((set(go["agents"]), set(go["projects"])), (set(AGENTS), {"shop", "blog"}))
        self.assertEqual(go["id"], hashlib.sha256(b"shell\tgo test").hexdigest()[:8])
        lint = self.group(rows, "shell", "make lint")
        self.assertEqual((lint["sessions"], lint["causes"]), (1, {"exit code only": 6}))
        self.assertLess(rows.index(go), rows.index(lint), "three sessions rank above six failures in one")
        ranks = [(-row["sessions"], -row["events"]) for row in rows]
        self.assertEqual(sorted(ranks), ranks, "by sessions, then by events")
        masked = self.ask("groups", "--signal", "masked")
        self.assertEqual([("make check", 3)], [(row["target"], row["sessions"]) for row in masked], "a run that hides its failure, not a file that is read")

        shown = self.ask("show", go["id"])
        self.assertEqual(len(shown), 3)
        for pointers in (shown, go["evidence"]):
            self.assertTrue(pointers, "a group has evidence")
            for row in pointers:
                line = self.home.line(row["file"], row["line"])
                self.assertTrue(any(name in line for name in planted.values()), "%s holds the call" % row["file"])
        self.friction("show", "00000000", exit=1)
        self.friction("groups", "--nonsense", exit=2)

    @check("program", 8)
    def test_tokens_against_ccusage(self):
        one, two = "2026-11-16", "2026-11-17"
        a, b, c = (10, 100, 1000, 10000), (20, 300, 0, 5000), (7, 70, 700, 7000)
        claude = self.home.session("claude", at="2026-11-16T22:50:00")
        answer = new_id()
        # One answer in three records, whose usage grows after the first.
        claude.claude("assistant", **claude.said([{"type": "text", "text": "Reading – ok"}], (10, 1, 1000, 10000), answer))
        launch = claude.run("make build", use=a, answer=answer)
        claude.run("make test", use=a, answer=answer)
        claude.at("2026-11-16T23:10:00")
        claude.run("make lint", use=b)
        child = self.home.session("claude", parent=claude, launched_by=launch, at="2026-11-16T12:00:00")
        child.run("make docs", use=c)
        resumed = self.home.session("claude", at="2026-11-17T10:00:00")
        resumed.rows += [{**row, "sessionId": resumed.id} for row in claude.rows]
        resumed.run("make docs", use=c)

        def add(*rows):
            return [sum(column) for column in zip(*rows)]
        d, e = (10, 100, 0, 1000), (30, 40, 0, 500)
        codex = self.home.session("codex", at="2026-11-16T22:50:00")
        codex.run("make build")
        codex.count_tokens(d, d)
        codex.count_tokens(d, d)
        codex.at("2026-11-16T23:10:00")
        codex.count_tokens(e, add(d, e))
        copilot = self.home.session("copilot")
        total = (0, 0, 0, 0)
        for turn, use in enumerate((a, b)):
            copilot.event("assistant.turn_start", turnId=str(turn))
            copilot.run("make build")
            copilot.usage_record(use)
            copilot.event("assistant.turn_end", turnId=str(turn))
            total = add(total, use)
            copilot.close(total)
            copilot.event("session.resume", eventCount=len(copilot.rows))
        self.home.save()
        used = {"claude": {one: add(a, c), two: add(b, c)}, "codex": {one: list(d), two: list(e)}, "copilot": {one: total}}

        folders = {name: os.path.join(self.home.folder, FOLDER[agent])
                   for name, agent in (("CLAUDE_CONFIG_DIR", "claude"), ("CODEX_HOME", "codex"), ("COPILOT_HOME", "copilot"))}
        reference = {}
        for agent in AGENTS:
            done = self.start(["ccusage", agent, "daily", "--json", "--offline"], LOG_LEVEL="0", **folders)
            self.assertEqual(done.returncode, 0, "ccusage: " + done.stderr[-300:])
            reference[agent] = {day["date"]: [day[key] for key in ("inputTokens", "outputTokens", "cacheCreationTokens", "cacheReadTokens")]
                                for day in json.loads(done.stdout)["daily"]}
        self.planted(used, reference, "ccusage finds the tokens that were planted")
        got = collections.defaultdict(dict)
        for row in self.ask("tokens"):
            got[row["agent"]][row["day"]] = [row[key] for key in ("input", "output", "cache_write", "cache_read")]
        self.assertEqual(reference, dict(got), "tokens by agent and day, against ccusage")

    @check("ours", 8)
    def test_tokens_of_groups(self):
        claude = self.home.session("claude")
        answer = new_id()
        for command in ("make build", "make test"):
            # Two calls side by side in one answer.
            claude.at("2026-11-16T09:00:00")
            claude.run(command, "failed", use=(5, 1000, 0, 0), answer=answer)
        claude.run("git status", use=(5, 0, 0, 0))
        claude.run("make test", "failed", use=(5, 300, 0, 0))
        copilot = self.home.session("copilot")
        copilot.event("assistant.turn_start", turnId="0")
        for command in ("make build", "make docs"):
            copilot.run(command, "failed")
        copilot.usage_record((5, 600, 0, 0))
        copilot.event("assistant.turn_end", turnId="0")
        copilot.close((5, 600, 0, 0))
        self.home.save()
        answers = {row["message"]["id"]: row["message"]["usage"]["output_tokens"] for row in self.home.records(".claude") if row["type"] == "assistant"}
        self.planted(1300, sum(answers.values()), "output tokens, each answer once")

        rows = self.ask("groups")
        for target, tokens in (("make build", 500 + 300), ("make test", 500 + 300), ("make docs", 300)):
            self.assertAlmostEqual(self.group(rows, "shell", target)["tokens"], tokens, delta=1, msg="output tokens of " + target)
        self.assertEqual(sum(row["output"] for row in self.ask("tokens")), 1900, "the shares add up to the total")
        self.assertIn("estimate", self.friction("groups").lower(), "the split is labelled as an estimate")

    @check("ours", 10)
    def test_compare(self):
        for agent in AGENTS:
            for day, sessions, bad in (("2026-11-03", 4, 2), ("2026-11-10", 5, 1)):
                for n in range(sessions):
                    session = self.home.session(agent, at=day + "T09:00:00")
                    session.run("make build", "failed" if n < bad else "ok")
                    session.run("make test")
                    session.run("make lint", "failed" if day == "2026-11-03" and n == 0 else "ok")
        self.home.save()
        items = [row["payload"]["item"] for row in self.home.records(".codex") if "item" in row["payload"]]
        self.planted(4, sum(item["status"] == "failed" for item in items), "failed commands of Codex")
        periods = ("--before", "2026-11-02..2026-11-08", "--after", "2026-11-09..2026-11-15")
        for agent in AGENTS:
            rows = self.ask("compare", *periods, "--agent", agent, period=())
            build = self.group(rows, "shell", "make build")
            for side, sessions, per_100 in (("before", 2, 50), ("after", 1, 20)):
                self.assertEqual((build[side]["sessions"], build[side]["events"]), (sessions, sessions), "%s, %s" % (agent, side))
                self.assertAlmostEqual(build[side]["per_100"], per_100, delta=0.5)
            lint = self.group(rows, "shell", "make lint")
            self.assertEqual((lint["before"]["sessions"], lint["after"]["sessions"]), (1, 0), "a friction that is gone")
        groups = self.ask("groups", period=("--since", "2026-11-02", "--until", "2026-11-08"))
        self.assertEqual(self.group(groups, "shell", "make build")["sessions"], 6, "the first period agrees with groups")

    @check("ours", 11)
    def test_report(self):
        for agent in AGENTS:
            session = self.home.session(agent)
            session.say("Build it")
            for n in range(40):
                path = "/work/shop/f%d.py" % n
                session.call({"claude": "Edit", "copilot": "edit", "codex": "apply_patch"}[agent], {"file_path": path, "path": path}, "failed", "String to replace not found")
                session.run("make build", "failed")
            session.run("sleep 60", seconds=60)
            session.say("No, that is wrong")
        self.home.save()
        self.planted(3, len(list(pathlib.Path(self.home.folder).rglob("*.jsonl"))), "session files")
        page = self.friction("report")
        self.assertLessEqual(len(page.splitlines()), 60, "lines of the page")
        self.assertIn("make build", page, "the page names the worst target")
        whole = json.loads(self.friction("report", "--json"))
        for name in TABLES:
            # ADR-001 does not say where a table sits, so both places are taken.
            holder = whole if name in whole else whole.get("rows")
            self.assertIn(name, holder, "the report holds a table")
            table = holder[name]["rows"] if isinstance(holder[name], dict) else holder[name]
            self.assertEqual(self.ask(name), table, "the report says the same as " + name)
        options = ["--home", self.home.folder, "--json", *NOVEMBER]
        first = self.start([sys.executable, "-B", "-m", "friction", *options, "groups"], PYTHONPATH=str(ROOT / "src"))
        self.assertEqual(first.returncode, 0, "options before the command")
        self.assertEqual(json.loads(first.stdout)["rows"], self.ask("groups"), "options before or after the command")

    def leaky(self):
        """Sessions with the marker in every place that holds text."""
        for agent in AGENTS:
            session = self.home.session(agent)
            session.say("Build it " + MARK)
            session.rows.append('{"type": "user", "broken": "%s' % MARK)
            for command in ("API_KEY=%s make build", "TOKEN='%s and more' make build", "curl -sS 'https://me:%s@shop.example/a?token=1'",
                            "mysql -u root -p%s shop", "/opt/%s/bin/deploy --now", "git clone https://%s@shop.example/a.git",
                            "export PASS=%s; make docs", "sh -c 'PASS=%s make all'", "psql postgres://me:%s@db/shop", "make %s", "sleep 1; echo %s"):
                session.run(command % MARK, "failed", "\x1b[31mfatal: %s\x07 permission denied" % MARK)
            path = "/private/%s/notes.txt" % MARK
            session.call({"claude": "Read", "copilot": "view", "codex": "view_image"}[agent], {"file_path": path, "path": path}, "failed", MARK)
            session.run("make check", "ok", "FAILED tests/%s.py\n%s" % (MARK, MARK * 50000))
            session.say("No, I said %s" % MARK)
            if agent == "claude":
                session.run("make lint", "flagged", MARK, denial="user-rejected")
                session.queue("don't use " + MARK)
                session.stop()
                session.claude("summary", summary=MARK, gitBranch=MARK)
                child = self.home.session(agent, parent=session, launched_by=new_id("toolu_"))
                child.run("make " + MARK, "failed", MARK)
        self.home.save()

    @check("os", 12)
    def test_nothing_leaves(self):
        self.leaky()

        def state():
            return {str(p): (p.stat().st_mtime_ns, hashlib.sha256(p.read_bytes()).hexdigest())
                    for p in sorted(self.folder.rglob("*")) if p.is_file()}
        # The same sandbox must stop a connection and a write, or it proves nothing.
        control = ("import socket\nfor act in (lambda: open(%r, 'w'), lambda: socket.create_connection(('127.0.0.1', 9), 2)):\n"
                   "    try: act(); print('allowed')\n    except PermissionError: print('refused')\n" % str(self.folder / "control"))
        done = self.start(["sandbox-exec", "-p", SANDBOX, sys.executable, "-B", "-c", control])
        self.assertEqual(done.stdout.split(), ["refused", "refused"], "the sandbox control: " + done.stderr[-300:])
        before = state()
        for command in (("sessions",), ("groups", "--json"), ("report", "--json")):
            self.assertEqual(self.friction(*command), self.friction(*command, sandbox=True), "%s without network and writes" % command[0])
        self.assertEqual(before, state(), "no file is made or changed")

    @check("ours", 12, 9)
    def test_no_text_is_shown(self):
        self.leaky()
        for agent in AGENTS:
            text = json.dumps(list(self.home.records(FOLDER[agent])))
            self.assertGreater(text.count(MARK), 50000, "the made-up files are wrong: no marker")
        groups = self.ask("groups")
        self.assertLessEqual({"shell", "read"}, {row["kind"] for row in groups}, "kinds of groups")
        build = self.group(groups, "shell", "make build")
        periods = ("--before", "2026-11-02..2026-11-08", "--after", "2026-11-09..2026-11-22")
        for command in [(name,) for name in TABLES] + [("report",), ("show", build["id"]), ("compare", *periods)]:
            for form in ((), ("--json",)):
                out = self.friction(*command, *form, period=() if command[0] == "compare" else NOVEMBER)
                self.assertEqual(out.find(MARK), -1, "text of a session is in the output of %s" % " ".join((command[0], *form)))
        page = self.friction("show", build["id"], "--text")
        self.assertIn(MARK, page, "show --text gives the text")
        self.assertIsNone(re.search(r"[\x00-\x08\x0b-\x1f\x7f]", page), "control characters are escaped")


def main():
    names = unittest.defaultTestLoader.getTestCaseNames(Checks)
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(map(Checks, names)))
    marks = [getattr(Checks, name) for name in names]
    print("source of truth:", ", ".join("%s %d" % (label, sum(mark.label == label for mark in marks)) for label in ("program", "data", "os", "ours")))
    print("checks per intent:", ", ".join("%d: %d" % (n, sum(n in mark.intents for mark in marks)) for n in range(1, 13)))
    return not result.wasSuccessful()


if __name__ == "__main__":
    sys.exit(main())
