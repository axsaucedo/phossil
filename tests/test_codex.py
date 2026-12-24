"""Sessions, calls, refusals and tokens of Codex, against other programs and planted answers. Also all three agents side by side."""
import json
import subprocess
import unittest

from helper import (CODEX, COPILOT, P, answer, asked, begun, ccusage, command, count, ended, entry, friction, home, jq, meta, opened, result, rows, save, source,
                    start, tokens, told, total, usage)

A, B = CODEX + "a.jsonl", CODEX + "b.jsonl"
ONE, TWO, SIX = (10, 100, 0, 1000), (20, 200, 0, 2000), (60, 600, 0, 6000)


def unmarked(said):
    """The number in the note on Codex calls without a mark."""
    return [note["count"] for note in said["notes"] if note["error"] == "unmarked Codex calls"]


def child(parent):
    """A subagent's file: its own head, then the head and the calls of its parent."""
    return [meta("b", "12:10", "a"), *parent, asked("k9", "12:11"), command("exec-9", "12:12", "failed", 1), told("k9", "12:13")]


class Tokens(unittest.TestCase):
    @source("program")
    def test_every_step_of_a_session_equals_ccusage(self):
        lines = [meta("a", "12:00"), count("12:01", ONE, ONE)]
        with home({A: lines}) as folder:
            def equal(want):
                self.assertEqual(tokens(folder), ccusage(folder, agent="codex"))
                self.assertEqual(tokens(folder), want)
            equal({"2026-01-10": [10, 100, 0, 1000]})
            # The same total is told again, then the session goes on over midnight in Berlin.
            lines += [count("12:02", ONE, ONE), count("22:59", ONE, TWO), count("23:01", (40, 400, 0, 4000), SIX)]
            save(folder, A, lines)
            equal({"2026-01-10": [20, 200, 0, 2000], "2026-01-11": [40, 400, 0, 4000]})
            # A compaction on the server has no token_count. An answer that has both counts once.
            more = (70, 700, 0, 7000)
            lines += [entry("token_usage_record", "23:02", response_id="r1", usage=usage(ONE)), count("23:02", ONE, more),
                      entry("token_usage_record", "23:03", response_id="r2", usage=usage((1, 2, 0, 3))), entry("compacted", "23:04", compaction_response_id="r2", message="")]
            save(folder, A, lines)
            equal({"2026-01-10": [20, 200, 0, 2000], "2026-01-11": [51, 502, 0, 5003]})
            # The file is archived while its first place is still there.
            save(folder, ".codex/archived_sessions/" + A.rsplit("/")[-1], lines)
            equal({"2026-01-10": [20, 200, 0, 2000], "2026-01-11": [51, 502, 0, 5003]})

    @source("program")
    def test_a_fork_that_copies_the_counts_of_its_parent_equals_ccusage(self):
        parent = [meta("a", "12:00"), count("12:01", ONE, ONE), count("12:02", ONE, TWO)]
        fork = [meta("b", "12:10", "a"), parent[0], count("12:10", ONE, ONE), count("12:10", ONE, TWO), count("12:20", (40, 400, 0, 4000), SIX)]
        with home({A: parent, B: fork}) as folder:
            self.assertEqual(tokens(folder), ccusage(folder, agent="codex"))
            self.assertEqual(tokens(folder), {"2026-01-10": [60, 600, 0, 6000]})


class Sessions(unittest.TestCase):
    @source("program")
    def test_every_session_file_is_found_and_names_its_parent(self):
        parent = [meta("a", "12:00"), asked("k1", "12:01"), told("k1", "12:02")]
        with home({A: parent, B: child(parent), ".codex/archived_sessions/rollout-2026-01-09T12-00-00-c.jsonl": [meta("c", "11:00", cwd="/work/yard")]}) as folder:
            (folder / ".codex/history.jsonl").write_text("not a session\n")
            found = subprocess.run(["/usr/bin/find", ".codex", "-name", "rollout-*.jsonl"], cwd=folder, capture_output=True, text=True, check=True).stdout.split()
            table = rows(folder, "sessions")
            self.assertEqual(sorted(row["file"] for row in table), sorted(found))
            # Of the heads in a file the first is its own.
            heads = json.loads(jq('reduce (inputs | select(.type == "session_meta")) as $r ({}; .[input_filename] //= [$r.payload.id, $r.payload.parent_thread_id]) | [.[]]',
                                  [folder / name for name in found], "-n"))
            self.assertEqual(sorted([row["session"], row["parent"]] for row in table), sorted(heads))
            self.assertEqual({row["session"]: (row["project"], row["calls"]) for row in table}, {"a": ("shop", 1), "b": ("shop", 2), "c": ("yard", 0)})


class Calls(unittest.TestCase):
    @source("program")
    def test_the_status_of_commands_counted_by_jq(self):
        lines = [meta("a", "12:00")] + [command(f"exec-{n}", "12:01", "failed" if n % 3 else "completed", n % 3) for n in range(10)]
        with home({A: lines, B: [meta("b", "12:10", "a"), *lines, command("exec-99", "12:11", "failed", -1)]}) as folder:
            raw = jq('[inputs.payload | select(.type == "item_completed") | .item] | unique_by(.id) | group_by(.status) | map({key: .[0].status, value: length}) | from_entries',
                     [folder / A, folder / B], "-n")
            (row,) = rows(folder, "calls")
            self.assertEqual({"completed": row["ok"], "failed": row["failed"]}, json.loads(raw))
            self.assertEqual((row["tool"], row["calls"], row["failed"]), ("command", 11, 7))

    @source("ours")
    def test_every_outcome_and_who_refused_step_by_step(self):
        lines = [meta("a", "12:00"), asked("k1", "12:01"), command("exec-1", "12:01"), command("exec-2", "12:01", "failed", 1), told("k1", "12:02"),
                 asked("k2", "12:03"), told("k2", "12:04", "Script failed\nWall time 1 s"), asked("k3", "12:05", "wait_agent", "function_call"),
                 command("exec-3", "12:05", "declined", -1, "exec_command failed: rejected by user"),
                 command("exec-4", "12:05", "declined", -1, "automatic approval review denied the action"),
                 command("exec-5", "12:05", "declined", -1, "rejected by configuration")]
        with home({A: lines}) as folder:
            said = friction(folder, "calls")
            table = {row["tool"]: {name: row[name] for name in ("calls", "ok", "failed", "refused", "unmarked") if row[name]} for row in said["rows"]}
            self.assertEqual(table, {"command": {"calls": 5, "ok": 1, "failed": 1, "refused": 3}, "exec": {"calls": 2, "failed": 1, "unmarked": 1}, "wait_agent": {"calls": 1, "unmarked": 1}})
            self.assertEqual(unmarked(said), [2])
            who = rows(folder, "refusals")
            self.assertEqual({(row["tool"], row["by"]): row["count"] for row in who}, {("command", by): 1 for by in ("owner", "classifier", "rule")})
            # An end of such a call says nothing about how it went. One more is asked.
            save(folder, A, [*lines, told("k3", "12:06", "completed", "function_call_output"), asked("k4", "12:07", "send_message", "function_call")])
            said = friction(folder, "calls")
            self.assertEqual((total(said["rows"], "unmarked"), unmarked(said)), (3, [3]))
            self.assertIn("3 unmarked Codex calls", start(folder, "calls", "--since", "2026-01-01", "--until", "2026-01-31").stdout)
            # The note is about the calls that are asked for.
            self.assertEqual(friction(folder, "calls", "--agent", "copilot")["notes"], [])
            self.assertEqual(friction(folder, "calls", "--since", "2026-01-11", "--until", "2026-01-12")["notes"], [])

    @source("ours")
    def test_a_child_that_repeats_its_parent_counts_its_own_calls_only(self):
        parent = [meta("a", "12:00"), asked("k1", "12:01"), told("k1", "12:02", "Script failed")]
        with home({A: parent}) as folder:
            self.assertEqual({row["session"]: row["calls"] for row in rows(folder, "sessions")}, {"a": 1})
            save(folder, B, child(parent))
            table = rows(folder, "sessions")
            self.assertEqual({row["session"]: (row["parent"], row["calls"]) for row in table}, {"a": (None, 1), "b": ("a", 2)})
            self.assertEqual([total(rows(folder, "calls"), name) for name in ("calls", "ok", "failed", "unmarked")], [3, 0, 2, 1])

    @source("ours")
    def test_broken_lines_are_told_and_skipped(self):
        bad = [b"\n", b'{"type":"event_ms\n', b"[1]\n", {**asked("x1", "12:01"), "timestamp": "soon"}, {**asked("x2", "12:01"), "payload": None},
               entry("event_msg", "12:01", type="item_completed", item={"type": "CommandExecution", "id": "x3", "status": "completed"})]
        last = json.dumps(command("exec-1", "12:03")).encode()
        with home({A: [meta("a", "12:00"), *bad, asked("k1", "12:02"), last[:50]], B: []}) as folder:
            said = friction(folder, "calls")
            self.assertEqual(total(said["rows"], "calls"), 1)
            self.assertEqual([(note["file"], note["line"]) for note in said["notes"] if note["line"]], [(A, line) for line in (3, 4, 5, 6, 7, 9)])
            save(folder, A, [meta("a", "12:00"), asked("k1", "12:02"), last + b"\n"])
            said = friction(folder, "calls")
            self.assertEqual((total(said["rows"], "calls"), total(said["rows"], "ok"), len(said["notes"])), (2, 1, 1))


class Together(unittest.TestCase):
    @source("ours")
    def test_the_agents_side_by_side(self):
        tree = "/work/shop/.github/worktrees/fix-1"
        files = {P + "s1.jsonl": [answer("12:00", (1, 2, 3, 4), [("t1", "Bash")]), result("t1", "12:01")],
                 COPILOT + "one/events.jsonl": [opened("one", "12:00", tree), begun("c1", "12:01"), ended("c1", "12:02", code=1)],
                 A: [meta("a", "12:00", cwd=tree), command("exec-1", "12:01"), count("12:01", ONE, ONE)]}
        with home(files) as folder:
            table = rows(folder, "calls", "--project", "shop")
            self.assertEqual({(row["agent"], row["tool"], row["calls"], row["failed"]) for row in table}, {("claude", "Bash", 1, 0), ("copilot", "bash", 1, 1), ("codex", "command", 1, 0)})
            for agent in ("claude", "copilot", "codex"):
                self.assertEqual(rows(folder, "calls", "--agent", agent), [row for row in table if row["agent"] == agent])
            self.assertEqual([(row["agent"], row["output"]) for row in rows(folder, "tokens")], [("claude", 2), ("codex", 100)])
            # The option may stand on either side of the command, with a space or an equals sign.
            for args in (["--agent", "copilot", "calls"], ["--agent=copilot", "calls"], ["calls", "--agent=copilot"]):
                self.assertEqual([row["agent"] for row in rows(folder, *args)], ["copilot"], args)
            # Once each agent has been at work on the next day too, the sessions still count once.
            save(folder, A, [*files[A], command("exec-2", "2026-01-11T12:00:00.000Z")])
            self.assertEqual({row["session"]: row["calls"] for row in rows(folder, "sessions")}, {"s1": 1, "one": 1, "a": 2})
            self.assertEqual([row["session"] for row in rows(folder, "sessions", "--since", "2026-01-11", "--until", "2026-01-11")], ["a"])

    @source("ours")
    def test_a_home_with_one_agent_only(self):
        for agent, name, lines in (("copilot", COPILOT + "one/events.jsonl", [opened("one", "12:00"), begun("c1", "12:01"), ended("c1", "12:02")]),
                                   ("codex", A, [meta("a", "12:00"), command("exec-1", "12:01")])):
            with home({name: lines}) as folder:
                said = friction(folder, "calls")
                self.assertEqual(([(row["agent"], row["ok"]) for row in said["rows"]], said["notes"]), ([(agent, 1)], []))
                self.assertEqual([row["agent"] for row in rows(folder, "sessions")], [agent])
