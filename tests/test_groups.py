"""Signals, waiting, groups and show, against jq, the published keys and planted answers."""
import collections
import json
import subprocess
import time
import unittest

from helper import (CODEX, COPILOT, P, answer, asked, begun, command, count, ended, entry, event, friction, home, jq, meta, opened, published, queued, record,
                    result, rows, save, source, start, told, tokens, total, typed, used)

ONE, A = COPILOT + "one/events.jsonl", CODEX + "a.jsonl"
AUTUMN = ("--since", "2026-09-01", "--until", "2026-11-30")
JANUARY = ("--since", "2026-01-01", "--until", "2026-01-31")
STOP = [{"type": "text", "text": "[Request interrupted by user for tool use]"}]


def groups(folder, *args):
    """The groups by kind and target."""
    return {(row["kind"], row["target"]): row for row in rows(folder, "groups", *args)}


def signals(folder, *args):
    return {key: row["signals"] for key, row in groups(folder, *args).items()}


def shown(folder, key, *args):
    """What show says about one group: signal, session, line."""
    return [(row["signal"], row["session"], row["line"]) for row in rows(folder, "show", groups(folder)[key]["id"], *args)]


def shell(call, at, run, **more):
    return answer(at, calls=[(call, "Bash", {"command": run})], **more)


def edits(call, at, path, tool="Edit", **more):
    return answer(at, calls=[(call, tool, {"file_path": path})], **more)


def item(text, at, number):
    """What a person types into Codex."""
    return entry("event_msg", at, type="item_completed", item={"type": "UserMessage", "id": f"i{number}", "content": [{"type": "text", "text": text}]})


def by_program(session):
    head = meta(session, "12:00")
    head["payload"]["source"] = "exec"
    return head


class Signals(unittest.TestCase):
    @source("ours")
    def test_failed_refused_and_masked_for_each_agent(self):
        bad = "running\nFAIL one test\n"
        claude = [shell("t1", "12:00", "make test"), result("t1", "12:01", "Exit code 2\nno such file", error=True),
                  shell("t2", "12:02", "make test"), result("t2", "12:03", bad), shell("t3", "12:04", "make test"), result("t3", "12:05", "no", error=True, denial="permission-rule"),
                  shell("t4", "12:06", "cat log.txt"), result("t4", "12:07", bad), shell("t5", "12:08", "git show"), result("t5", "12:09", bad),
                  shell("t6", "12:10", "grep -r FAIL ."), result("t6", "12:11", bad), shell("t7", "12:12", "make test"), result("t7", "12:13", "it did not FAIL")]
        copilot = [opened("one", "12:00"), begun("c1", "12:01", arguments={"command": "make test"}), ended("c1", "12:02", code=1, result={"content": "timed out"}),
                   begun("c2", "12:03", arguments={"command": "make test"}), ended("c2", "12:04", code=0, result={"content": bad})]
        codex = [meta("a", "12:00"), command("e1", "12:01", "failed", 1, "Permission denied", run="make test"), command("e2", "12:02", text=bad, run="make test"),
                 command("e3", "12:03", "declined", -1, "rejected by user", run="make test")]
        with home({P + "s1.jsonl": claude, ONE: copilot, A: codex}) as folder:
            table = groups(folder)
            self.assertEqual(set(table), {("shell", "make test")})
            row = table["shell", "make test"]
            self.assertEqual(row["signals"], {"failed": 3, "refused": 2, "masked": 3})
            self.assertEqual(row["causes"], {"not found": 1, "timeout": 1, "permission": 1})
            self.assertEqual([row[name] for name in ("sessions", "events", "agents", "projects")], [3, 8, ["claude", "codex", "copilot"], ["shop"]])
            self.assertEqual(shown(folder, ("shell", "make test"), "--agent", "claude"), [("failed", "s1", 2), ("masked", "s1", 4), ("refused", "s1", 6)])

    @source("ours")
    def test_causes_in_their_order(self):
        cases = {"InputValidationError: x": "bad call", "String to replace not found in file": "edit mismatch", "file too large to read": "too large",
                 "Command timed out after 2m": "timeout", "SyntaxError: invalid": "syntax", "Permission denied": "permission", "Connection refused": "network",
                 "No such file or directory": "not found", "3 failed, 2 passed": "check failed", "Traceback (most recent call last)": "exception",
                 "Exit code 3": "exit code only", "timed out, no such file": "timeout", "x" * 4000 + " timed out": "exit code only"}
        lines = []
        for number, text in enumerate(cases):
            lines += [shell(f"t{number}", f"12:{number:02}", "make"), result(f"t{number}", f"12:{number:02}", text, error=True)]
        lines += [answer("13:00", calls=[("t99", "WebFetch")]), result("t99", "13:01", "odd", error=True)]
        with home({P + "s1.jsonl": lines}) as folder:
            table = groups(folder)
            self.assertEqual(table["shell", "make"]["causes"], dict(collections.Counter(cases.values())))
            self.assertEqual(table["tool", "WebFetch"]["causes"], {"other": 1})

    @source("ours")
    def test_a_streak_is_ended_by_an_ok_only(self):
        def bad(number, day="10"):
            return [shell(f"t{number}", f"2026-01-{day}T12:{number:02}:00.000Z", "make"), result(f"t{number}", f"2026-01-{day}T12:{number:02}:30.000Z", error=True)]
        lines = [*bad(1), *bad(2)]
        with home({P + "s1.jsonl": lines}) as folder:
            self.assertEqual(rows(folder, "groups", "--signal", "streak"), [])
            # A refusal and another tool stand between.
            lines += [shell("t3", "12:03", "make"), result("t3", "12:03", error=True, denial="permission-rule"),
                      answer("12:04", calls=[("r1", "Read")]), result("r1", "12:04"), *bad(5, "11"), *bad(6, "11")]
            save(folder, P + "s1.jsonl", lines)
            self.assertEqual(signals(folder, "--signal", "streak"), {("shell", "make"): {"failed": 4, "refused": 1, "streak": 1}})
            self.assertEqual([one for one in shown(folder, ("shell", "make")) if one[0] == "streak"], [("streak", "s1", 2)])
            # The streak belongs to the day of its first call, and is seen whole on that day.
            self.assertEqual(signals(folder, "--since", "2026-01-10", "--until", "2026-01-10")["shell", "make"], {"failed": 2, "refused": 1, "streak": 1})
            self.assertEqual(signals(folder, "--since", "2026-01-11", "--until", "2026-01-11")["shell", "make"], {"failed": 2})
            # An ok ends it. A subagent has a row of its own.
            good = [shell("t0", "12:02", "make"), result("t0", "12:02:50")]
            good[0]["timestamp"] = good[1]["timestamp"] = "2026-01-10T12:02:50.000Z"
            save(folder, P + "s1.jsonl", [*lines[:4], *good, *lines[4:]])
            save(folder, P + "s1/subagents/agent-a.jsonl", bad(20))
            self.assertEqual(signals(folder)["shell", "make"], {"failed": 5, "refused": 1})

    @source("ours")
    def test_a_stop_is_one_signal_on_the_last_call(self):
        claude = [typed("go", "11:59"), shell("t1", "12:00", "make lint"), result("t1", "12:01"), shell("t2", "12:02", "make run"),
                  result("t2", "12:03", "stopped", error=True, denial="interrupted"), record("user", STOP, "12:03")]
        copilot = [opened("one", "12:00"), begun("c1", "12:01", arguments={"command": "make run"}), event("abort", "12:02", reason="user_initiated")]
        codex = [meta("a", "12:00"), command("e1", "12:01", run="make run"), entry("event_msg", "12:02", type="turn_aborted", reason="interrupted", turn_id="x")]
        other = [by_program("b"), command("e2", "12:01", run="make run"), entry("event_msg", "12:02", type="turn_aborted", reason="interrupted", turn_id="y")]
        with home({P + "s1.jsonl": claude, ONE: copilot, A: codex, CODEX + "b.jsonl": other}) as folder:
            self.assertEqual(signals(folder), {("shell", "make run"): {"stopped": 3}})
            self.assertEqual(sorted(shown(folder, ("shell", "make run"))), [("stopped", "a", 3), ("stopped", "one", 3), ("stopped", "s1", 6)])


class Corrections(unittest.TestCase):
    @source("ours")
    def test_the_target_is_the_one_the_words_point_at(self):
        def talk(words, *more):
            return [typed("please do it", "12:00"), edits("t1", "12:01", "/work/shop/src/fare.py"), result("t1", "12:01"), edits("t2", "12:02", "/work/shop/src/port.py"),
                    result("t2", "12:02"), shell("t3", "12:03", "make lint"), result("t3", "12:03"), *more, typed(words, "12:09")]
        no = [shell("t4", "12:04", "make deploy"), result("t4", "12:04", "no", error=True, denial="user-rejected")]
        for words, more, target in (("no, fare.py holds whole cents", [], "shop/src/fare.py"), ("No. Not like this", [], "shop/src/port.py"),
                                    ("stop calling make lint", [], "make lint"), ("don't, fare.py is first", no, "make deploy")):
            with home({P + "s1.jsonl": talk(words, *more)}) as folder:
                found = groups(folder, "--signal", "corrected")
                self.assertEqual({key[1]: row["signals"]["corrected"] for key, row in found.items()}, {target: 1}, words)
        # Without an edit it is the last command.
        with home({P + "s1.jsonl": [typed("go", "12:00"), shell("t1", "12:01", "make a"), result("t1", "12:01"), shell("t2", "12:02", "go vet"), result("t2", "12:02"),
                                    typed("wrong", "12:03")]}) as folder:
            self.assertEqual(signals(folder), {("shell", "go vet"): {"corrected": 1}})

    @source("ours")
    def test_which_messages_correct(self):
        yes = ("no", "Nope.", "not that one", "stop", "wait, what", "hold on", "wrong file", "Don't do that", "Don’t do that", "do not push", "undo it", "revert that",
               "hm, I said cents", "but I meant the other", "I asked for tests", "You didn’t run it", "you forgot the docs", "why did you change it", "it is still not green", "still broken",
               "Hang on, whole cents", "Thanks. Please don't run all of them", "Yes, but you don't need the slow one", "Did you try it?", "That's the old folder", "hm, that's not what it does")
        never = ("now do the next", "nothing else, thanks", "know what? fine", "scratch that, use parquet", "No, scratch that, use parquet", "no " + "x" * 700, "x" * 301 + " I said no",
                 "<command-name>/stop</command-name>", "notes are fine", "looks good")
        lines = [typed("no, this is the first message", "11:00"), shell("t1", "11:01", "make a"), result("t1", "11:01")]
        for number, words in enumerate(yes + never):
            lines.append(typed(words, f"12:{number:02}"))
        with home({P + "s1.jsonl": lines}) as folder:
            self.assertEqual([line for _, _, line in shown(folder, ("shell", "make a"))], list(range(4, 4 + len(yes))))
            # The first message after a stop counts whatever it says, and only that one.
            save(folder, P + "s1.jsonl", [*lines[:3], record("user", STOP, "11:02"), typed("scratch that, use parquet", "11:03"), typed("looks good", "11:04")])
            self.assertEqual(shown(folder, ("shell", "make a")), [("stopped", "s1", 4), ("corrected", "s1", 5)])

    @source("ours")
    def test_only_the_words_of_the_owner_count(self):
        lines = [typed("go", "12:00"), shell("t1", "12:01", "make a"), result("t1", "12:01")]
        others = [queued("no, not from him", "12:02", "peer"), record("user", "no", "12:02", origin={"kind": "task-notification"}), record("user", "no", "12:02", isMeta=True),
                  record("user", "no", "12:02", isCompactSummary=True), record("user", "no", "12:02", entrypoint="sdk-py")]
        sub = [record("user", "go", "12:00"), shell("t2", "12:01", "make b"), record("user", "no", "12:02")]
        with home({P + "s1.jsonl": lines + others, P + "s1/subagents/agent-a.jsonl": sub}) as folder:
            self.assertEqual(groups(folder), {})
            # One typed while the agent works, and one of an older file without an origin.
            save(folder, P + "s1.jsonl", [*lines, *others, queued("no, stop", "12:03"), record("user", "still broken", "12:04")])
            self.assertEqual(shown(folder, ("shell", "make a")), [("corrected", "s1", 9), ("corrected", "s1", 10)])

    @source("ours")
    def test_a_session_that_goes_on_in_a_second_file(self):
        first = [typed("go", "12:00"), shell("t1", "12:01", "make a"), result("t1", "12:01", error=True), typed("no, wrong", "12:02")]
        with home({P + "s1.jsonl": first, P + "s2.jsonl": [*first, typed("still broken", "13:00")]}) as folder:
            self.assertEqual(shown(folder, ("shell", "make a")), [("failed", "s1", 3), ("corrected", "s1", 4), ("corrected", "s2", 5)])
            self.assertEqual(groups(folder)["shell", "make a"]["sessions"], 2)

    @source("ours")
    def test_the_other_agents(self):
        def says(text, at, **more):
            return event("user.message", at, content=text, transformedContent=text, **more)
        copilot = [opened("one", "12:00"), says("go", "12:00"), begun("c1", "12:01", "edit", arguments={"path": "/work/shop/a.py"}), ended("c1", "12:01"),
                   says("no, from a program", "12:02", source="system"), {**says("no, from an agent", "12:02"), "agentId": "x"}, says("no, not there", "12:03")]
        codex = [meta("a", "12:00"), item("go", "12:00", 1), command("e1", "12:01", run="make a"), item("wrong one", "12:02", 2)]
        other = [by_program("b"), item("go", "12:00", 3), command("e2", "12:01", run="make a"), item("wrong one", "12:02", 4)]
        with home({ONE: copilot, A: codex, CODEX + "b.jsonl": other}) as folder:
            self.assertEqual(signals(folder), {("edit", "shop/a.py"): {"corrected": 1}, ("shell", "make a"): {"corrected": 1}})
            self.assertEqual(shown(folder, ("edit", "shop/a.py")) + shown(folder, ("shell", "make a")), [("corrected", "one", 7), ("corrected", "a", 4)])


class Waiting(unittest.TestCase):
    def minutes(self, folder, *args):
        return {(row["agent"], row["kind"]): (row["calls"], round(row["hours"] * 60, 3)) for row in rows(folder, "waiting", *args)}

    @source("ours")
    def test_the_kinds(self):
        kinds = {"sleep 5": "sleep", "sleep 5; tail log": "sleep", "for i in 1 2; do sleep 1; done": "loop", "until curl -s x; do\n  sleep 2\ndone": "loop",
                 "timeout 60 bash -c 'while true; do sleep 1; done'": "loop", "gh run watch 1": "poll", "ph wait x": "poll", "gh pr checks --watch": "poll", "tail -f log": "poll",
                 "echo 'sleep 5'": None, "make sleep": None, "git commit -m 'tail -f'": None}
        lines = []
        for number, run in enumerate(list(kinds)):
            lines += [shell(f"t{number}", f"12:{number:02}", run), result(f"t{number}", f"12:{number:02}")]
        for number, (tool, kind) in enumerate({"Poll": "poll", "TaskOutput": "poll", "BashOutput": "poll", "Monitor": "poll", "AskUserQuestion": "owner", "Agent": "agent", "Read": None}.items()):
            lines += [answer(f"13:{number:02}", calls=[(f"u{number}", tool)]), result(f"u{number}", f"13:{number:02}")]
            kinds[tool] = kind
        copilot = [opened("one", "12:00")]
        for number, tool in enumerate(("read_bash", "read_agent", "ask_user", "task")):
            copilot += [begun(f"c{number}", "12:01", tool), ended(f"c{number}", "12:01")]
        codex = [meta("a", "12:00"), asked("k1", "12:01", "wait", "function_call"), asked("k2", "12:01", "wait_agent", "function_call"), asked("k3", "12:01", "request_user_input", "function_call")]
        want = {("claude", kind): number for kind, number in collections.Counter(kinds.values()).items() if kind}
        want |= {("claude", "all"): sum(want.values()) - 1, ("copilot", "poll"): 2, ("copilot", "owner"): 1, ("copilot", "agent"): 1, ("copilot", "all"): 3,
                 ("codex", "poll"): 2, ("codex", "owner"): 1, ("codex", "all"): 2}
        with home({P + "s1.jsonl": lines, ONE: copilot, A: codex}) as folder:
            self.assertEqual({key: calls for key, (calls, _) in self.minutes(folder).items()}, want)
            table = signals(folder)
            # A wait without a more telling target is named after its kind.
            self.assertEqual({key: table[key]["waiting"] for key in table if key[0] == "waiting"},
                             {("waiting", "sleep"): 2, ("waiting", "loop"): 3, ("waiting", "poll"): 9, ("waiting", "owner"): 3, ("waiting", "agent"): 2})
            self.assertEqual({key[1] for key in table if key[0] != "waiting"}, {"gh run", "gh pr", "ph wait"})

    @source("ours")
    def test_overlapping_waits_of_a_session_and_its_subagents_count_once(self):
        def nap(call, begin, end):
            return [shell(call, begin, "sleep 600"), result(call, end)]
        files = {P + "s1.jsonl": [*nap("t1", "12:00", "12:10"), answer("12:20", calls=[("q1", "AskUserQuestion")]), result("q1", "12:50")],
                 P + "s1/subagents/agent-a.jsonl": nap("t2", "12:05", "12:15"), P + "s1/subagents/agent-b.jsonl": nap("t3", "12:06", "12:08")}
        with home(files) as folder:
            self.assertEqual(self.minutes(folder), {("claude", "sleep"): (3, 15), ("claude", "owner"): (1, 30), ("claude", "all"): (3, 15)})
            row = groups(folder)["waiting", "sleep"]
            self.assertEqual((row["sessions"], row["events"], round(row["hours"], 6)), (1, 3, 0.25))
            # Another session at the same time is time of its own.
            save(folder, P + "s2.jsonl", nap("t4", "12:00", "12:10"))
            self.assertEqual(self.minutes(folder)["claude", "sleep"], (4, 25))
            self.assertEqual(groups(folder)["waiting", "sleep"]["sessions"], 2)

    @source("ours")
    def test_work_in_the_background_is_no_waiting(self):
        lines = [answer("12:00", calls=[("t1", "Bash", {"command": "sleep 60", "run_in_background": True})]), result("t1", "12:01"),
                 shell("t2", "12:02", "sleep 60"), result("t2", "12:03", toolUseResult={"backgroundTaskId": "b1"}),
                 answer("12:04", calls=[("t3", "Agent")]), result("t3", "12:05", toolUseResult={"isAsync": True, "status": "async_launched"})]
        copilot = [opened("one", "12:00"), begun("c1", "12:01", arguments={"command": "sleep 60", "mode": "async"}), ended("c1", "12:02"),
                   begun("c2", "12:01", "task", arguments={"mode": "background"}), ended("c2", "12:02")]
        with home({P + "s1.jsonl": lines, ONE: copilot}) as folder:
            self.assertEqual((rows(folder, "waiting"), rows(folder, "groups")), ([], []))
            save(folder, ONE, [*copilot, begun("c3", "12:03", "task", arguments={"mode": "sync"}), ended("c3", "12:04")])
            self.assertEqual(self.minutes(folder), {("copilot", "agent"): (1, 1), ("copilot", "all"): (1, 1)})

    @source("ours")
    def test_the_same_command_three_times_is_a_status_row_and_no_signal(self):
        def look(call, at, run="git status", **more):
            return [shell(call, at, run), result(call, at, **more)]
        nap = [shell("n1", "12:02", "sleep 30"), result("n1", "12:03")]
        lines = [*look("t1", "12:01"), *nap, *look("t2", "12:04"), *look("t3", "12:05")]
        with home({P + "s1.jsonl": lines[:-2]}) as folder:
            self.assertNotIn(("claude", "status"), self.minutes(folder))
            save(folder, P + "s1.jsonl", lines)
            self.assertEqual(self.minutes(folder), {("claude", "status"): (3, 0), ("claude", "sleep"): (1, 1), ("claude", "all"): (4, 1)})
            self.assertEqual(signals(folder), {("waiting", "sleep"): {"waiting": 1}})
            # Other work between them, or a failed one, and it is no such row.
            for more in (look("t2", "12:04", "make"), look("t2", "12:04", error=True)):
                save(folder, P + "s1.jsonl", [*look("t1", "12:01"), *more, *look("t3", "12:05"), *look("t4", "12:06")])
                self.assertEqual(self.minutes(folder), {})


class Split(unittest.TestCase):
    def parts(self, folder, *args):
        said = friction(folder, "groups", *args)
        return {row["target"]: row["tokens"] for row in said["rows"]}, {note["error"]: note["count"] for note in said["notes"] if note["error"].startswith("output tokens")}

    @source("ours")
    def test_a_script_gives_its_part_to_its_calls(self):
        inner = dict(message={"model": "<synthetic>"}, ranByToolUseId="t1")

        def bad(call):
            return result(call, "12:05", error=True)
        lines = [answer("12:00", (1, 600, 0, 0), [("t1", "REPL"), ("t2", "WebFetch")]),
                 answer("12:01", calls=[("t3", "Bash", {"command": "make a"})], **inner), answer("12:01", calls=[("t4", "Bash", {"command": "make b"})], **inner),
                 answer("12:02", calls=[("t5", "Skill")], **inner), bad("t2"), bad("t3"), bad("t4"), result("t5", "12:05"), bad("t1"),
                 answer("12:10", (1, 50, 0, 0)), answer("12:11", (1, 7, 0, 0), [("t6", "Read", {"file_path": "/work/shop/a.py"})]), result("t6", "12:12")]
        with home({P + "s1.jsonl": lines}) as folder:
            table, rest = self.parts(folder)
            self.assertEqual(table, {"WebFetch": 300, "make a": 100, "make b": 100, "REPL": 0})
            self.assertEqual(rest, {"output tokens of no call": 50, "output tokens of calls without a signal": 107})
            self.assertEqual(sum(table.values()) + sum(rest.values()), tokens(folder)["2026-01-10"][1])
            self.assertIn("estimate", start(folder, "groups", *JANUARY).stdout)
            # A call with two signals has its tokens once.
            save(folder, P + "s1.jsonl", [typed("go", "11:00"), *lines[:1], bad("t1"), bad("t2"), typed("no", "12:20")])
            self.assertEqual(self.parts(folder), ({"WebFetch": 300, "REPL": 300}, {"output tokens of no call": 0, "output tokens of calls without a signal": 0}))

    @source("ours")
    def test_the_other_agents(self):
        copilot = [opened("one", "12:00"), event("assistant.turn_start", "12:00", turnId="1"), used("12:01", (1, 100, 0, 0)), begun("c1", "12:01", "view", arguments={"path": "/work/shop/a"}),
                   begun("c2", "12:01", "sql"), ended("c1", "12:02", success=False), ended("c2", "12:02"), event("assistant.turn_end", "12:02", turnId="1"),
                   event("assistant.turn_start", "12:03", turnId="2"), used("12:03", (1, 11, 0, 0)), event("assistant.turn_end", "12:03", turnId="2")]
        codex = [meta("a", "12:00"), entry("turn_context", "12:00", turn_id="x", cwd="/work/shop"), asked("k1", "12:01"), command("e1", "12:02", "failed", 1, run="make a"),
                 command("e2", "12:02", run="make b"), told("k1", "12:03"), count("12:03", (1, 60, 0, 0), (1, 60, 0, 0)), asked("k2", "12:04", "send_message", "function_call"),
                 count("12:05", (1, 40, 0, 0), (2, 100, 0, 0)), entry("turn_context", "12:06", turn_id="y", cwd="/work/shop"), count("12:06", (1, 9, 0, 0), (3, 109, 0, 0))]
        with home({ONE: copilot, A: codex}) as folder:
            self.assertEqual(self.parts(folder, "--agent", "copilot"), ({"shop/a": 50}, {"output tokens of no call": 11, "output tokens of calls without a signal": 50}))
            self.assertEqual(self.parts(folder, "--agent", "codex"), ({"make a": 25}, {"output tokens of no call": 9, "output tokens of calls without a signal": 75}))


class Targets(unittest.TestCase):
    SECRET = "hunter2zebra"
    COMMANDS = {
        "make test": "make test", "cd /work/shop && make -C sub -j 4 test 2>&1 | tail -5": "make test", "git -C /x/y push origin main": "git push", "make lint; echo done": "make lint",
        "sudo -u bob /usr/local/bin/pytest -x tests": "pytest", "time timeout 60 env A=1 go test ./...": "go test", "timeout -k 5 60s go vet": "go vet", "bash -c 'cd x && npm run build'": "npm run",
        "TZ=UTC pytest -q": "pytest", "docker compose down -v": "docker compose", "docker --context far ps": "docker ps", "./scripts/reset.sh": "reset.sh", "bash scripts/reset.sh now": "reset.sh",
        "ls missing": "ls", "cat a | grep b": "cat", "python3 - <<'EOF'\nimport os\nrm -rf x; zebra\nEOF": "python3", "go test ./... # then zebra": "go test",
        "for f in a b; do ruff check $f; done": "ruff", "if make a; then echo yes; fi": "make a", "x=$(curl http://h) && jest": "jest", "make TEST_ALL": "make", "make V=1 all": "make all",
        "git commit -m \"it's; done\nmake zebra\"": "git commit", "(cd a && cargo -q build)": "cargo build", "make \\\n  docs": "make docs", "git log > out.txt && true": "git log",
    }
    SECRETS = ("TOKEN=%s make a", "export TOKEN=%s; make a", "make a --password %s", "make a -p%s", "make a https://u:%s@host/x?key=%s", "make a 'unclosed %s", 'make a "unclosed %s; %s',
               "make a <<< %s", "make a <<EOF\n%s\nEOF", "make a <<EOF\n%s", "X=(%s %s) make a", "make a | %s", "make a # %s", "env TOKEN=%s make a", "make a > %s", "PW='x %s' make a",
               "curl() { :; }; make a $(echo %s)", "make a $B; echo '%s", "make a &>%s", 'make a "$(echo "x; %s y")"',
               'make a "$(echo "x (%s; %s y)")"', 'make a "`echo "x; %s y"`"')
    ODD = ("./%s=x y", "%s! a", "'my %s tool' a", "https://u:%s@host/run a", "$%s a", "A%s a", "git A%s", "make --token=%s", "git %s=1")

    def failed(self, commands, folder):
        """The target of each command, from the pointers of the groups. Each is a failed call in a session of its own."""
        for number, run in enumerate(commands):
            save(folder, f"{P}c{number}.jsonl", [shell(f"t{number}", "12:00", run), result(f"t{number}", "12:01", error=True)])
        found = {}
        for row in rows(folder, "groups"):
            for one in rows(folder, "show", row["id"]) if row["events"] > 5 else row["evidence"]:
                found[int(one["file"].rsplit("/c")[-1][:-6])] = (row["kind"], row["target"])
        return found

    @source("ours")
    def test_the_program_that_does_the_work(self):
        with home() as folder:
            found = self.failed(self.COMMANDS, folder)
            self.assertEqual({run: found[number] for number, run in enumerate(self.COMMANDS)}, {run: ("shell", target) for run, target in self.COMMANDS.items()})

    @source("ours")
    def test_no_secret_becomes_a_target(self):
        with home() as folder:
            runs = [run.replace("%s", self.SECRET) for run in self.SECRETS + self.ODD]
            found = self.failed(runs, folder)
            self.assertEqual({run: found[number][1] for number, run in enumerate(runs)},
                             dict(zip(runs, ["make a"] * len(self.SECRETS) + ["other"] * 6 + ["git", "make", "git"])))
            for shape in ([], ["--json"]):
                self.assertNotIn(self.SECRET, start(folder, "groups", *JANUARY, *shape).stdout)

    @source("ours")
    def test_very_long_lines_do_not_hang(self):
        long = ["a " * 200_000, "'" * 200_001, "$(" * 100_000, "<<x\n" * 100_000, "for sleep " * 40_000, "\\" * 200_001, '"\\' * 100_000, "make a " + "x" * 400_000, "FOO=" * 100_000, "bash -c " * 50_000,
                "'\"" * 100_000, "timeout " * 50_000, "a=(" * 100_000,
                '"$(' * 100_000, '"' + '$(a "b" (c) ' * 30_000, '"$(' + "$() (a) " * 30_000]
        lines = [typed("go", "11:00")]
        for number, run in enumerate(long):
            lines += [shell(f"t{number}", "12:00", run), result(f"t{number}", "12:01", run * 2, error=number % 2 > 0), typed("no " + run, "12:02"), typed(run, "12:03")]
        lines += [edits("e1", "12:04", "/work/shop" + "/a" * 100_000), result("e1", "12:05", error=True)]
        with home({P + "s1.jsonl": lines}) as folder:
            begin = time.monotonic()
            self.assertGreater(len(rows(folder, "groups")), 0)
            self.assertLess(time.monotonic() - begin, 30)

    @source("ours")
    def test_files_by_project_and_path(self):
        tree = "/work/shop/.github/worktrees/fix-1"
        cases = [("/work/shop/src/a.py", "/work/shop", "shop/src/a.py"), (tree + "/src/a.py", tree, "shop/src/a.py"), (tree + "/src/a.py", "/work/shop", "shop/src/a.py"),
                 (tree + "/src/a.py", tree + "/src", "shop/src/a.py"), ("/work/shop/.claude/worktrees/b/src/a.py", tree, "shop/src/a.py"), ("src/a.py", "/work/shop", "shop/src/a.py"),
                 ("/etc/hosts", "/work/shop", "outside"), ("/work/shopping/a.py", "/work/shop", "outside"), ("/work/shop/../x", "/work/shop", "outside")]
        with home() as folder:
            for number, (path, cwd, _) in enumerate(cases):
                save(folder, f"{P}c{number}.jsonl", [edits(f"t{number}", "12:00", path, cwd=cwd), result(f"t{number}", "12:01", error=True, cwd=cwd)])
            self.assertEqual({key: row["events"] for key, row in groups(folder).items()}, {("edit", "shop/src/a.py"): 6, ("edit", "outside"): 3})
            # Reading is a group of its own.
            save(folder, P + "r.jsonl", [edits("r1", "12:00", "/work/shop/src/a.py", "Read"), result("r1", "12:01", error=True)])
            self.assertIn(("read", "shop/src/a.py"), groups(folder))


class Show(unittest.TestCase):
    LINES = [typed("go", "12:00"), shell("t1", "12:01", "make a"), result("t1", "12:02", "Exit code 1\n\x1b[31mred", error=True), typed("no, wrong", "12:03"),
             shell("t2", "12:04", "sleep 5; make a"), result("t2", "12:05"), shell("t3", "12:06", "make a"), result("t3", "12:07", "no", error=True, denial="user-rejected"),
             shell("t4", "12:08", "make a"), result("t4", "12:09", "ok\npanic: x"), record("user", STOP, "12:10")]

    @source("ours")
    def test_the_text_behind_each_pointer(self):
        with home({P + "s1.jsonl": self.LINES}) as folder:
            (row,) = rows(folder, "groups")
            found = rows(folder, "show", row["id"], "--text")
            name = ".claude/projects/" + P + "s1.jsonl"
            self.assertEqual([(one["signal"], one["session"], one["file"], one["line"], one["text"]) for one in found], [
                ("failed", "s1", name, 3, "Exit code 1\n\x1b[31mred"), ("corrected", "s1", name, 4, "no, wrong"), ("waiting", "s1", name, 5, "sleep 5; make a"),
                ("refused", "s1", name, 8, "no"), ("masked", "s1", name, 10, "ok\npanic: x"), ("stopped", "s1", name, 11, STOP[0]["text"])])
            self.assertEqual([{key: one[key] for key in one if key != "text"} for one in found], rows(folder, "show", row["id"]))
            self.assertEqual(row["evidence"], [{"file": one["file"], "line": one["line"]} for one in found[:5]])
            said = start(folder, "show", row["id"], "--text", *JANUARY).stdout
            self.assertIn("\\x1b[31mred", said)
            self.assertNotIn("\x1b", said)
            self.assertNotIn("wrong", start(folder, "show", row["id"], *JANUARY).stdout)

    @source("ours")
    def test_the_text_of_the_other_agents(self):
        copilot = [opened("one", "12:00"), event("user.message", "12:00", content="go"), begun("c1", "12:01", arguments={"command": "make a"}),
                   ended("c1", "12:02", code=1, result={"content": "copilot red"}), event("user.message", "12:03", content="no, copilot")]
        codex = [meta("a", "12:00"), item("go", "12:00", 1), command("e1", "12:01", "failed", 1, "codex red", run="make a"), item("no, codex", "12:03", 2),
                 asked("k1", "12:04"), told("k1", "12:05", "Script failed\nred")]
        with home({ONE: copilot, A: codex}) as folder:
            table = groups(folder)
            self.assertEqual({one["text"] for one in rows(folder, "show", table["shell", "make a"]["id"], "--text")}, {"copilot red", "no, copilot", "codex red", "no, codex"})
            self.assertEqual([one["text"] for one in rows(folder, "show", table["tool", "exec"]["id"], "--text")], ["Script failed\nred"])

    @source("ours")
    def test_the_ways_to_call_it(self):
        with home({P + "s1.jsonl": self.LINES + [edits("t9", "12:20", "/work/shop/a.py"), result("t9", "12:21", error=True)]}) as folder:
            table = {row["target"]: row for row in rows(folder, "groups")}
            name = table["make a"]["id"]
            for signal in ("failed", "refused", "masked", "waiting", "stopped", "corrected", "streak"):
                want = [row for row in table.values() if signal in row["signals"]]
                self.assertEqual(rows(folder, "groups", "--signal", signal), want)
                self.assertEqual(rows(folder, "--signal=" + signal, "groups"), want)
            want = rows(folder, "show", name, "--text")
            for args in (["--text", "show", name], ["show", "--text", name], ["--project", "shop", "show", "--agent=claude", name, "--text"]):
                self.assertEqual(rows(folder, *args), want, args)
            self.assertEqual(friction(folder, "show", name, "--days=7", "--until=2026-01-11")["period"], {"since": "2026-01-05", "until": "2026-01-11"})
            self.assertEqual(len(rows(folder, "show", name, table["shop/a.py"]["id"])), len(want) + 1)
            for unknown in ("00000000", name[:4]):
                done = start(folder, "show", unknown, *JANUARY)
                self.assertEqual((done.returncode, done.stdout), (1, ""))
            for wrong in (["show"], ["groups", name], ["calls", "--text"], ["calls", "--signal", "failed"], ["groups", "--signal", "sad"]):
                done = start(folder, *wrong)
                self.assertEqual((done.returncode, done.stdout), (2, ""), wrong)


class Published(unittest.TestCase):
    # What a target is called here, and those of the sessions the key names where that target itself fails, is refused or is spoken of.
    # The others show elsewhere: 1c7a4d2f as a failed make lint, 2d8b5e30 on the right package. Problems that show in no single target are left out: blind P4 and P7, blind2 P3, P4 and P8.
    BLIND = [("edit", "tidewater/tidewater/models/generated.py", "4fad7052 83e1b496"), ("shell", "pytest", "0b6f3c1e 3e9c6f41 61cf9274 94f2c5a7"),
             ("edit", "tidewater/tidewater/transforms/qc.py", "72d0a385"), ("edit", "tidewater/tests/test_noaa_client.py", "3e9c6f41 83e1b496"),
             ("shell", "make test-all", "1c7a4d2f 50be8163 94f2c5a7")]
    BLIND2 = [("shell", "go test", "1687e1bc 40d8ce86 47d3ec4a 63fda14f"), ("edit", "ferrydesk/internal/api/handlers.go", "1687e1bc 84a5b3a0 5cc47008 24cbd043"),
              ("shell", "make lint", "1687e1bc 5cc47008 90d6e85c 47d3ec4a"), ("shell", "go run", "84a5b3a0 9edec11d")]

    def planted(self, project, wanted):
        with published() as folder:
            first = {(row["kind"], row["target"]): row["id"] for row in rows(folder, "groups", "--project", project, *AUTUMN)[:15]}
            for kind, target, sessions in wanted:
                self.assertIn((kind, target), first)
                found = {row["session"][:8] for row in rows(folder, "show", first[kind, target], *AUTUMN)}
                self.assertLessEqual(set(sessions.split()), found, target)

    @source("data")
    def test_the_problems_of_the_first_key_are_among_the_first_groups(self):
        self.planted("tidewater", self.BLIND)

    @source("data")
    def test_the_problems_of_the_second_key_are_among_the_first_groups(self):
        self.planted("ferrydesk", self.BLIND2)

    @source("program")
    def test_every_flagged_line_that_jq_finds_is_a_pointer(self):
        flagged = 'fromjson? | select(.type == "user") | select(.message.content | arrays | any(.[]; .is_error == true)) | [(input_filename | split("/") | last), input_line_number]'
        with published() as folder:
            files = sorted((folder / ".claude/projects").rglob("*.jsonl"))
            theirs = [tuple(json.loads(line)) for line in jq(flagged, files, "-R", "-c").splitlines()]
            table = rows(folder, "groups", *AUTUMN)
            found = [row for row in rows(folder, "show", *(row["id"] for row in table), *AUTUMN) if row["signal"] in ("failed", "refused")]
            self.assertEqual(sorted((row["file"].rsplit("/")[-1], row["line"]) for row in found), sorted(theirs))
            self.assertEqual(sum(row["signals"].get("failed", 0) for row in table), total(rows(folder, "calls", *AUTUMN), "failed"))

    @source("ours")
    def test_the_order_and_the_ids(self):
        with published() as folder:
            table = rows(folder, "groups", *AUTUMN)
            self.assertEqual(table, sorted(table, key=lambda row: (-row["sessions"], -row["events"])))
            self.assertEqual(len({row["id"] for row in table}), len(table))
            for row in table:
                self.assertEqual((sum(row["signals"].values()), len(row["evidence"])), (row["events"], min(5, row["events"])))
            for row in table[:3]:
                digest = subprocess.run(["/usr/bin/shasum", "-a", "256"], input=f"{row['kind']}\t{row['target']}", capture_output=True, text=True, check=True).stdout
                self.assertEqual(digest[:8], row["id"])
