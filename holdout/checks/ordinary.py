"""Holdout checks: the ordinary ways to call friction, and the ordinary things sessions hold. One subtest per agent."""
import collections
import datetime
import json
import os
import re
import subprocess
import sys
import zoneinfo

from sessions import SHELL, Home, new_id
from tools import AGENTS, NOVEMBER, ROOT, TABLES, Tools, check

COUNTS = ("sessions", "calls", "refusals", "tokens")
FRICTION = ("waiting", "groups", "report")
SIGNALS = ("failed", "refused", "masked", "streak", "waiting", "stopped", "corrected")


class Ordinary(Tools):
    def rows(self, command, *args, **more):
        """The rows of a command, or of each table of the report."""
        if command != "report":
            return {command: self.ask(command, *args, **more)}
        whole = json.loads(self.friction(command, *args, "--json", **more))
        return {name: whole[name] for name in TABLES}

    def fresh(self, name):
        self.home = Home(str(self.folder / name))
        os.makedirs(self.home.folder)
        return self.home

    # How the program is called.

    def forms(self, agents, commands):
        for agent in agents:
            for project in ("shop", "blog"):
                session = self.home.session(agent, cwd="/work/" + project)
                session.say("Build it")
                session.run("make build", "failed")
                session.run("sleep 3600", seconds=3600)
                if agent == "claude":
                    session.run("git push", "flagged", "no", denial="user-rejected")
                if agent == "codex":
                    session.run("git push", "declined", "rejected by user")
                    session.count_tokens((3, 60, 0, 100), (3, 60, 0, 100))
                if agent == "copilot":
                    session.event("permission.completed", requestId="r1", result={"kind": "denied-interactively-by-user"})
                    session.close((3, 60, 0, 100))
        self.home.save()
        home = self.home.folder
        for command in commands:
            with self.subTest(command=command):
                want = self.friction(command, "--json")
                for args in (("--home", home, *NOVEMBER, "--json", command), ("--json", command, "--home=" + home, "--since=2026-11-01", "--until=2026-11-30"),
                             ("--since", "2026-11-01", command, "--until", "2026-11-30", "--home", home, "--json")):
                    done = self.raw(*args)
                    self.assertEqual((done.returncode, done.stdout), (0, want), "options before, after and around " + command)
                page = self.friction(command)
                self.assertIn({"waiting": "sleep", "groups": "make build", "tokens": "2026-11-16"}.get(command, "shop"), page, "the page of " + command)
                for agent in agents:
                    for args in (("--agent", agent, "--project", "blog"), ("--project=blog", "--agent=" + agent)):
                        for name, rows in self.rows(command, *args).items():
                            self.assertTrue(rows, "%s holds rows of %s" % (name, agent))
                            for row in rows:
                                self.assertEqual(row.get("agent", agent), agent)
                                self.assertEqual(row.get("project", "blog"), "blog")
                                self.assertEqual((row.get("agents", [agent]), row.get("projects", ["blog"])), ([agent], ["blog"]))
                            if name == "tokens":
                                self.assertEqual(sum(row["output"] for row in rows), 60, "tokens of one project")
                            if name == "waiting":
                                self.assertEqual({row["kind"]: row["calls"] for row in rows if row["calls"]}, {"sleep": 1, "all": 1})
                for name, rows in self.rows(command, "--project", "nowhere").items():
                    self.assertFalse([row for row in rows if row.get("calls", 1)], "%s of an unknown project" % name)
                for wrong in (("--agent", "gemini"), ("--since", "yesterday"), ("--days", "many"), ("--colour",)):
                    done = self.raw(command, "--home", home, *wrong)
                    self.assertEqual(done.returncode, 2, "%s %s" % (command, " ".join(wrong)))
                    self.assertTrue(done.stderr.strip(), "a wrong argument is explained")
        for args in ((), ("clals",)):
            self.assertEqual(self.raw(*args, "--home", home).returncode, 2, "no command, or an unknown one")

    @check("ours", 1, 2, 3, 8)
    def test_forms_of_counts(self):
        # One agent only, so that this runs before the other readers exist.
        self.forms(("claude",), COUNTS)

    @check("ours", 5, 7, 11)
    def test_forms_of_friction(self):
        self.forms(AGENTS, FRICTION)

    def days(self, agents, command, count):
        """Sessions counted back from today, in the zone of the program."""
        today = datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Berlin")).replace(hour=12, minute=0, second=0, microsecond=0)
        for agent in agents:
            for age in (1, 6, 7, 13, 14):
                self.home.session(agent, at=(today - datetime.timedelta(days=age)).astimezone(datetime.timezone.utc)).run("make build", "failed")
        self.home.save()
        for args, want in (((), 4), (("--days", "7"), 2), (("--days=7",), 2), (("--days", "14"), 4), (("--days=15",), 5)):
            for order in ((command, *args), (*args, command)):
                done = self.raw(*order, "--home", self.home.folder, "--json")
                self.assertEqual(done.returncode, 0, done.stderr[-300:])
                self.assertEqual(count(json.loads(done.stdout)["rows"]), want * len(agents), "sessions of friction %s" % " ".join(order))

    @check("ours", 1)
    def test_days_of_sessions(self):
        self.days(("claude",), "sessions", len)

    @check("ours", 7)
    def test_days_of_groups(self):
        self.days(AGENTS, "groups", lambda rows: self.group(rows, "shell", "make build")["sessions"])

    def quiet(self, commands):
        """Nothing to tell is an answer, not an error."""
        old = self.fresh("old")
        for agent in AGENTS:
            session = old.session(agent, at="2026-09-01T09:00:00")
            session.say("Build it")
            session.run("make build", "failed")
        old.save()
        self.fresh("bare")
        for agent in ("claude/projects", "copilot/session-state", "codex/sessions"):
            os.makedirs(os.path.join(self.home.folder, "." + agent))
        for name in ("old", "bare", "nothing"):
            if name == "nothing":
                self.fresh(name)
            self.home.folder = str(self.folder / name)
            for command in commands:
                with self.subTest(home=name, command=command):
                    self.friction(command)
                    for table, rows in self.rows(command).items():
                        self.assertFalse([row for row in rows if table != "waiting" or row["calls"]], "%s of a home with nothing in the period" % table)

    @check("ours", 1, 2, 3, 8)
    def test_nothing_to_count(self):
        self.quiet(COUNTS)

    @check("ours", 5, 7, 10, 11)
    def test_nothing_to_report(self):
        self.quiet(FRICTION)
        periods = ("--before", "2026-11-02..2026-11-08", "--after", "2026-11-09..2026-11-15")
        self.assertEqual(self.ask("compare", *periods, period=()), [], "nothing to compare")
        self.friction("compare", *periods, period=())

    @check("ours", 1, 5, 7, 10, 11)
    def test_one_agent_only(self):
        for agent in AGENTS:
            with self.subTest(agent=agent):
                session = self.fresh(agent).session(agent)
                session.run("make build", "failed")
                session.run("sleep 600", seconds=600)
                self.home.save()
                for command in ("sessions", "calls", "waiting", "groups", "report"):
                    self.friction(command)
                    for name, rows in self.rows(command).items():
                        self.assertTrue(rows or name in ("refusals", "tokens"), "%s of a home with %s only" % (name, agent))
                rows = self.ask("compare", "--before=2026-11-02..2026-11-08", "--after=2026-11-16..2026-11-16", period=())
                self.assertEqual((self.group(rows, "shell", "make build")["before"]["per_100"], self.group(rows, "shell", "make build")["after"]["per_100"]), (0, 100))

    def cut_short(self, *args):
        """Like a pipe into head: the reader leaves after the first bytes."""
        env = {"PATH": os.environ["PATH"], "HOME": str(self.empty), "TZ": "Europe/Berlin", "PYTHONPATH": str(ROOT / "src")}
        with subprocess.Popen([sys.executable, "-B", "-m", "friction", *args, "--home", self.home.folder, *NOVEMBER],
                              cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
            first = process.stdout.read(20)
            process.stdout.close()
            errors = process.stderr.read().decode()
            process.wait(300)
        self.assertNotIn("No module named friction", errors, "the program is missing")
        self.assertEqual((len(first), errors), (20, ""), "friction %s into head" % " ".join(args))

    @check("ours", 1, 11)
    def test_head_of_sessions(self):
        for _ in range(700):
            self.home.session("claude").run("make build")
        self.home.save()
        self.assertGreater(len(self.friction("sessions", "--json")), 100000, "more than a pipe holds")
        self.cut_short("sessions", "--json")
        self.cut_short("sessions")

    @check("ours", 7, 9, 11)
    def test_head_of_groups(self):
        session = self.home.session("claude")
        for n in range(900):
            path = "/work/shop/a/rather/long/folder/file%d.py" % n
            session.call("Edit", {"file_path": path, "old_string": "a", "new_string": "b"}, "failed", "String to replace not found")
            session.run("make build", "failed")
        self.home.save()
        rows = self.ask("groups")
        self.assertEqual(len(rows), 901)
        for args in (("groups", "--json"), ("groups",), ("report",), ("show", self.group(rows, "shell", "make build")["id"], "--json")):
            self.cut_short(*args)

    # What sessions hold.

    @check("ours", 1)
    def test_sessions_in_detail(self):
        for agent in AGENTS:
            with self.subTest(agent=agent):
                session = self.fresh(agent).session(agent, at="2026-11-15T22:30:00")
                session.say("Build it")
                session.run("make build", "failed")
                launch = session.call({"claude": "Agent", "copilot": "task", "codex": "spawn_agent"}[agent], {"prompt": "look"})
                child = self.home.session(agent, parent=session, launched_by=launch, at="2026-11-15T22:40:00")
                child.run("make test")
                session.at("2026-11-16T08:00:00")
                session.run("make build")
                self.home.save()
                rows = self.ask("sessions")
                self.assertEqual(len(rows), 2, "a session and its subagent")
                main = next(row for row in rows if not row["parent"])
                times = [datetime.datetime.fromisoformat(main[name]) for name in ("start", "end")]
                self.assertTrue(all(time.utcoffset() is not None for time in times), "times have an offset")
                self.assertEqual(times[0], datetime.datetime.fromisoformat("2026-11-15T22:30:00+00:00" if agent != "claude" else "2026-11-15T22:30:05+00:00"))
                self.assertEqual(times[1], datetime.datetime.fromisoformat("2026-11-16T08:00:02+00:00"))
                self.assertEqual(main["session"], session.id)
                other = next(row for row in rows if row["parent"])
                self.assertEqual((other["session"], other["parent"]), (child.agent_id or child.id, session.id), "the ids of a subagent and its parent")
                monday = self.ask("sessions", period=("--since", "2026-11-16", "--until", "2026-11-16"))
                self.assertIn(session.id, [row["session"] for row in monday], "a session that goes on into the period is listed")
                calls = self.ask("calls", period=("--since", "2026-11-16", "--until", "2026-11-16"))
                self.assertEqual(sum(row["calls"] for row in calls if row["tool"] == SHELL[agent]), 1, "calls of the second day")
                self.assertEqual(self.ask("sessions", period=("--since", "2026-11-17", "--until", "2026-11-18")), [])

    @check("ours", 7)
    def test_targets_of_commands(self):
        commands = {
            "make build && make test": "make test", "make bench; echo done": "make bench", "go vet ./... 2>&1 | tail -20": "go vet",
            "cd /work/shop && git fetch && git merge main": "git merge", "cd /work/shop\nmake docs": "make docs",
            "(cd web && make web)": "make web", 'CI=1 NAME="a b" make check': "make check", 'git commit -m "fix a && rm b; make c | d"': "git commit",
            "python3 - <<'EOF'\nimport os\nx = 1; make = 2 && rm\nEOF": "python3", "cat > notes.md <<EOF\nmake it && rm x\nEOF\nmake lint": "make lint",
            "./scripts/run.sh --fast": "run.sh", "/usr/bin/docker compose up -d": "docker compose",
        }
        for agent in AGENTS:
            session = self.home.session(agent)
            for command in commands:
                session.run(command, "failed", "exit")
                session.run("true")
        self.home.save()
        rows = self.ask("groups", "--signal", "failed")
        self.assertEqual({target: 3 for target in commands.values()}, {row["target"]: row["sessions"] for row in rows}, "targets, each in three sessions")
        self.assertEqual({"shell"}, {row["kind"] for row in rows})

    @check("ours", 7, 9)
    def test_targets_of_files(self):
        for agent, tools in (("claude", ("Edit", "Read")), ("copilot", ("edit", "view"))):
            session = self.home.session(agent)
            for tool, kind in zip(tools, ("edit", "read")):
                for path in ("/work/shop/src/%s.py" % kind, "/work/shop-old/private.py", "/etc/hosts"):
                    session.call(tool, {"file_path": path, "path": path}, "failed", "no such file")
                    session.call(tool, {"file_path": "/work/shop/ok", "path": "/work/shop/ok"})
        self.home.save()
        rows = self.ask("groups")
        got = {(row["kind"], row["target"]): (row["sessions"], row["signals"]["failed"]) for row in rows}
        self.assertEqual({("edit", "shop/src/edit.py"): (2, 2), ("edit", "outside"): (2, 4), ("read", "shop/src/read.py"): (2, 2), ("read", "outside"): (2, 4)}, got)
        self.assertNotIn("shop-old", self.friction("groups"), "a path outside the project")

    @check("ours", 4, 6, 7, 9)
    def test_each_signal(self):
        for agent in AGENTS:
            session = self.home.session(agent)
            session.say("Build it")
            for n in range(3):
                # Not the same command, since that could be read as waiting for a status.
                session.run("make build JOBS=%d" % n, "failed")
            session.run("make check", "ok", "FAILED tests/a.py")
            session.run("sleep 600", seconds=600)
            if agent != "copilot":
                session.run("git push", *(("flagged", "no") if agent == "claude" else ("declined", "rejected by user")), **({"denial": "user-rejected"} if agent == "claude" else {}))
                session.say("No, never push")
            session.run("make docs")
            session.stop()
            session.say("go on with the page")
            session.run("make docs")
        self.home.save()
        rows = self.ask("groups")
        for signal in SIGNALS:
            with self.subTest(signal=signal):
                some = self.ask("groups", "--signal", signal)
                self.assertEqual(some, [row for row in rows if row["signals"].get(signal)], "the groups with this signal, their numbers whole")
                self.assertEqual(set().union(*(row["agents"] for row in some)), set(AGENTS) - ({"copilot"} if signal == "refused" else set()))
                self.assertEqual(self.raw("--signal=" + signal, "groups", "--home", self.home.folder, *NOVEMBER, "--json").stdout, self.friction("groups", "--signal", signal, "--json"))
                self.assertIn(some[0]["target"], self.friction("groups", "--signal", signal), "the page")
        self.friction("groups", "--signal", "annoyed", exit=2)
        build = self.group(rows, "shell", "make build")
        self.assertEqual((build["signals"], build["events"]), ({"failed": 9, "streak": 3}, 12), "a call with two signals counts twice")
        shown = self.ask("show", build["id"])
        self.assertEqual(collections.Counter(row["signal"] for row in shown), build["signals"], "show has a row for each signal")

    @check("ours", 6)
    def test_owner_words(self):
        for agent in AGENTS:
            with self.subTest(agent=agent):
                session = self.fresh(agent).session(agent)
                session.say("Build it")
                for n, text in enumerate(("Now run the tests", "Nothing else, thanks", "Note the new path", "Stopwatch code is next", "Not yet, scratch that, go on",
                                          "Looks good. Next one please")):
                    session.run("make build")
                    session.say(text)
                session.run("make build")
                # Two corrections, one of them straight after a stop: a call marked as stopped, then the marker.
                session.say("why did you change the port?")
                if agent == "claude":
                    session.run("make deploy", "flagged", "interrupted", denial="interrupted")
                else:
                    session.run("make deploy")
                session.stop()
                session.say("No, not to production")
                want = 2
                if agent == "claude":
                    session.run("make build")
                    session.queue("you forgot the changelog")
                    session.run("make build")
                    session.queue("and thanks for the tests")
                    want = 3
                session.run("make build")
                self.home.save()
                rows = self.ask("groups")
                self.assertEqual((self.signals(rows, "corrected"), self.signals(rows, "stopped")), (want, 1), "corrected and stopped by the owner")
                deploy = self.group(rows, "shell", "make deploy")
                self.assertEqual(deploy["signals"], {"stopped": 1, "corrected": 1}, "both are on the call that was stopped")
                self.assertIn("upper bound", self.friction("groups").lower(), "the page says what the count can't tell")

    @check("ours", 5)
    def test_parallel_waits(self):
        for agent in AGENTS:
            with self.subTest(agent=agent):
                main = self.fresh(agent).session(agent)
                for start, hours in (("09:00", 1), ("09:30", 1), ("11:00", 0.5)):
                    main.at("2026-11-16T%s:00" % start)
                    launch = main.call({"claude": "Agent", "copilot": "task", "codex": "spawn_agent"}[agent], {"prompt": "wait", "run_in_background": True, "mode": "background"}, seconds=1)
                    child = self.home.session(agent, parent=main, launched_by=launch, at="2026-11-16T%s:00" % start)
                    child.run("sleep %d" % (hours * 3600), seconds=int(hours * 3600))
                main.at("2026-11-16T09:15:00")
                main.call({"claude": "TaskOutput", "copilot": "read_agent", "codex": "wait_agent"}[agent], {"id": "1"}, seconds=3600)
                self.home.save()
                got = {row["kind"]: (row["calls"], round(row["hours"], 1)) for row in self.ask("waiting") if row["calls"]}
                self.assertEqual(got, {"sleep": (3, 2.0), "poll": (1, 1.0), "all": (4, 2.0)}, "a minute that two agents wait counts once")
                rows = self.ask("groups", "--signal", "waiting")
                self.assertEqual({row["sessions"] for row in rows}, {1}, "a session and its subagents are one")

    @check("ours", 5)
    def test_waiting_commands(self):
        session = self.home.session("claude")
        for command in ("for i in 1 2 3; do gh run view 7; sleep 20; done", "make build && sleep 5 && make smoke", "gh run watch 7", "tail -f build.log", "npm test --watch",
                        "ph wait p2 p3", "make sleep", "echo 'sleep 5'", "git log --grep sleep"):
            session.run(command, seconds=360)
        session.run("make build", seconds=1, fields={"run_in_background": True})
        self.home.save()
        got = {row["kind"]: row["calls"] for row in self.ask("waiting") if row["calls"]}
        self.assertEqual(got, {"loop": 1, "sleep": 1, "poll": 4, "all": 6}, "commands that wait, and commands that only name it")

    @check("ours", 2, 4, 5, 9)
    def test_period_cuts(self):
        first, second = ("--since", "2026-11-16", "--until", "2026-11-16"), ("--since", "2026-11-17", "--until", "2026-11-17")
        for agent in AGENTS:
            with self.subTest(agent=agent):
                session = self.fresh(agent).session(agent, at="2026-11-16T20:30:00")
                session.run("sleep 600", seconds=600)
                # Midnight in Berlin is at 23:00.
                calls = {}
                for when in ("16T22:50:00", "16T22:55:00", "17T00:05:00", "17T00:10:00"):
                    session.at("2026-11-" + when)
                    calls[session.run("make build RUN=" + when, "failed")] = when[:2]
                session.run("make build")
                late = self.home.session(agent, at="2026-11-16T22:30:00")
                late.run("sleep 7200", seconds=7200)
                self.home.save()
                whole = self.group(self.ask("groups"), "shell", "make build")
                self.assertEqual(whole["signals"], {"failed": 4, "streak": 1}, "one streak over midnight")
                streaks = 0
                for period, day in ((first, "16"), (second, "17")):
                    group = self.group(self.ask("groups", period=period), "shell", "make build")
                    self.assertEqual(group["signals"]["failed"], 2, "failures of one day")
                    streaks += group["signals"].get("streak", 0)
                    for row in self.ask("show", group["id"], period=period):
                        line = self.home.line(row["file"], row["line"])
                        self.assertEqual([when for name, when in calls.items() if name in line], [day], "evidence from the period")
                self.assertLessEqual(streaks, 1, "a streak that is cut does not become two")
                self.assertAlmostEqual(next(row["hours"] for row in self.ask("waiting", period=first) if row["kind"] == "sleep"), 2 + 1 / 6, delta=0.02, msg="a wait belongs to the day it starts on")
                self.assertFalse([row for row in self.ask("waiting", period=second) if row["calls"]], "and not to the next")

    @check("ours", 8)
    def test_tokens_of_scripts(self):
        with self.subTest(agent="claude"):
            session = self.fresh("claude").session("claude")
            session.claude("assistant", **session.said([{"type": "text", "text": "Thinking"}], (5, 77, 0, 0)))
            script = session.call("REPL", {"code": "run()"}, use=(5, 900, 0, 0))
            for command in ("make build", "make docs"):
                session.run(command, "failed", use=(0, 0, 0, 0))
                row = session.rows[-2]
                row["ranByToolUseId"], row["message"]["model"] = script, "<synthetic>"
            self.home.save()
            answer = json.loads(self.friction("groups", "--json"))
            self.assertEqual({row["target"]: round(row["tokens"]) for row in answer["rows"]}, {"make build": 450, "make docs": 450}, "the calls of a script share its part")
            self.assertTrue(any("no call" in str(note).lower() and re.search(r"\b77\b", str(note)) for note in answer["notes"]), "tokens of no call are in the notes")
        with self.subTest(agent="codex"):
            session = self.fresh("codex").session("codex")
            for command in ("make build", "make docs"):
                session.run(command, "failed")
            session.count_tokens((5, 400, 0, 0), (5, 400, 0, 0))
            session.new_turn()
            session.run("make lint", "failed")
            session.count_tokens((5, 50, 0, 0), (10, 450, 0, 0))
            self.home.save()
            rows = self.ask("groups")
            self.assertEqual({row["target"]: round(row["tokens"]) for row in rows}, {"make build": 200, "make docs": 200, "make lint": 50}, "the commands of a turn share its tokens")

    @check("ours", 10)
    def test_compare_in_detail(self):
        for agent in AGENTS:
            for day, count in (("03", 2), ("10", 4)):
                for n in range(count):
                    session = self.home.session(agent, at="2026-11-%sT09:00:00" % day, cwd="/work/shop" if n else "/work/blog")
                    launch = session.call({"claude": "Agent", "copilot": "task", "codex": "spawn_agent"}[agent], {"prompt": "look", "run_in_background": True})
                    child = self.home.session(agent, parent=session, launched_by=launch, at="2026-11-%sT09:10:00" % day, cwd=session.cwd)
                    child.run("make build", "failed" if n == 0 else "ok")
                    child.run("make lint", "ok" if day == "03" or n else "failed")
        self.home.save()
        home, before, after = self.home.folder, "2026-11-02..2026-11-08", "2026-11-09..2026-11-15"
        want = self.friction("compare", "--before", before, "--after", after, "--json", period=())
        for args in (("--before=" + before, "--after=" + after, "compare", "--json", "--home=" + home), ("compare", "--home", home, "--json", "--after", after, "--before", before)):
            done = self.raw(*args)
            self.assertEqual((done.returncode, done.stdout), (0, want), "options before and after compare")
        for agent, project, per_100 in (((), (), (50, 25)), (("--agent", "claude"), (), (50, 25)), ((), ("--project", "blog"), (100, 100))):
            rows = self.ask("compare", "--before", before, "--after", after, *agent, *project, period=())
            build, lint = (self.group(rows, "shell", target) for target in ("make build", "make lint"))
            self.assertEqual((build["before"]["per_100"], build["after"]["per_100"]), per_100, "per 100 main sessions")
            self.assertEqual({name: lint["before"][name] for name in ("sessions", "events", "per_100")}, {"sessions": 0, "events": 0, "per_100": 0}, "a friction that is new")
        page = self.friction("compare", "--before", before, "--after", after, period=())
        self.assertIn("make build", page, "the page")
        for wrong in ((), ("--before", before), ("--before", "last week", "--after", after), ("--before", "2026-11-02", "--after")):
            self.assertEqual(self.raw("compare", "--home", home, *wrong).returncode, 2, "compare %s" % " ".join(wrong))

    @check("ours", 9)
    def test_show_in_detail(self):
        for agent in AGENTS:
            with self.subTest(agent=agent):
                session = self.fresh(agent).session(agent)
                session.rows += ["", ""]
                name = session.run("make build", "failed", "line one\nüber\tthe limit 4711")
                self.home.save()
                group = self.group(self.ask("groups"), "shell", "make build")
                self.assertEqual(self.raw("show", group["id"], "--json", "--home", self.home.folder, *NOVEMBER).stdout,
                                 self.raw("--json", *NOVEMBER, "--home", self.home.folder, "show", group["id"]).stdout, "options before and after show")
                row, = self.ask("show", group["id"])
                self.assertIn(name, self.home.line(row["file"], row["line"]), "blank lines count")
                self.assertNotIn("text", row, "no text unless it is asked for")
                page = self.friction("show", group["id"])
                self.assertIn(row["file"], page)
                self.assertRegex(page, r"\b%d\b" % row["line"])
                self.assertNotIn("4711", page)
                self.assertIn("4711", self.ask("show", group["id"], "--text")[0]["text"], "the output of the failed call")
                self.assertIn("über", self.friction("show", "--text", group["id"]))
        # The last home holds Codex only, so for Claude Code its group is unknown.
        known = self.group(self.ask("groups"), "shell", "make build")["id"]
        for args, code in ((("show",), 2), (("show", known, "--agent", "claude"), 1), (("show", "nope"), 1)):
            self.friction(*args, exit=code)
