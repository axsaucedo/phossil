"""Sessions, calls, refusals and tokens of Copilot, against other programs and planted answers."""
import json
import subprocess
import unittest

from helper import COPILOT, begun, ccusage, closed, ended, event, friction, home, jq, opened, rows, save, source, start, tokens, total, used

ONE, TWO = COPILOT + "one/events.jsonl", COPILOT + "two/events.jsonl"


def refused(at, kind):
    return event("permission.completed", at, requestId="r", result={"kind": kind})


def helped(call, at, agent):
    return event("subagent.started", at, agent, toolCallId=call, agentName="explore")


def family():
    """A session that starts a subagent, which starts another."""
    return [opened("one", "12:00"), begun("c1", "12:01", "task"), helped("c1", "12:01", "a"), begun("c2", "12:02", "task", "a"), helped("c2", "12:02", "b"),
            begun("c3", "12:03", "view", "b"), ended("c3", "12:04", agent="b"), ended("c2", "12:05", agent="a"), ended("c1", "12:06")]


class Tokens(unittest.TestCase):
    @source("program")
    def test_closings_alone_equal_ccusage_by_day(self):
        first = [opened("one", "12:00"), closed("12:30", a=(10, 100, 1000, 10000), b=(1, 2, 3, 4))]
        with home({ONE: first}) as folder:
            self.assertEqual(tokens(folder), ccusage(folder, agent="copilot"))
            self.assertEqual(tokens(folder), {"2026-01-10": [11, 102, 1003, 10004]})
            # Resumed on the next day in Berlin: the totals run on.
            save(folder, ONE, [*first, closed("23:30", a=(20, 150, 1000, 30000), b=(1, 2, 3, 4)), closed("23:40", a=(20, 150, 1000, 30000), b=(1, 2, 3, 4))])
            save(folder, TWO, [opened("two", "13:00"), closed("13:30", a=(5, 6, 7, 8))])
            self.assertEqual(tokens(folder), ccusage(folder, agent="copilot"))
            self.assertEqual(tokens(folder), {"2026-01-10": [16, 108, 1010, 10012], "2026-01-11": [10, 50, 0, 20000]})

    @source("program")
    def test_the_answers_of_a_whole_session_add_up_to_its_closing(self):
        lines = [opened("one", "12:00"), used("12:01", (10, 100, 1000, 10000)), used("12:02", (1, 2, 3, 4), agent="a"), closed("12:30", a=(11, 102, 1003, 10004))]
        with home({ONE: lines}) as folder:
            self.assertEqual(tokens(folder), ccusage(folder, agent="copilot"))
            # Works on the 11th in Berlin and closes on the 12th. A closing puts all on its own day, an answer has its own.
            lines += [used("23:30", (5, 6, 7, 8)), closed("2026-01-12T12:00:00.000Z", a=(16, 108, 1010, 10012))]
            save(folder, ONE, lines)
            ours, theirs = tokens(folder), ccusage(folder, agent="copilot")
            self.assertEqual(list(map(sum, zip(*ours.values()))), list(map(sum, zip(*theirs.values()))))
            self.assertEqual(ours, {"2026-01-10": [11, 102, 1003, 10004], "2026-01-11": [5, 6, 7, 8]})


class Sessions(unittest.TestCase):
    @source("program")
    def test_every_session_file_and_every_subagent_is_found(self):
        with home({ONE: family(), TWO: [opened("two", "14:00", "/work/yard")], COPILOT + "three/other.jsonl": [opened("three", "14:00")]}) as folder:
            found = subprocess.run(["/usr/bin/find", ".copilot", "-name", "events.jsonl"], cwd=folder, capture_output=True, text=True, check=True).stdout.split()
            files = [folder / name for name in found]
            table = rows(folder, "sessions")
            self.assertEqual(sorted(row["file"] for row in table if not row["parent"]), sorted(found))
            agents = json.loads(jq('[inputs | select(.type == "subagent.started") | .agentId]', files, "-n"))
            self.assertEqual(sorted(row["session"] for row in table if row["parent"]), sorted(agents))

    @source("ours")
    def test_a_subagent_is_a_session_and_names_the_one_that_started_it(self):
        with home({ONE: family()}) as folder:
            table = {row["session"]: row for row in rows(folder, "sessions")}
            self.assertEqual({name: (row["parent"], row["calls"]) for name, row in table.items()}, {"one": (None, 1), "a": ("one", 1), "b": ("a", 1)})
            self.assertEqual({row["project"] for row in table.values()}, {"shop"})
            self.assertEqual((table["b"]["start"], table["b"]["end"]), ("2026-01-10T13:02:00+01:00", "2026-01-10T13:04:00+01:00"))


class Calls(unittest.TestCase):
    @source("program")
    def test_the_raw_flags_counted_by_jq(self):
        lines = [opened("one", "12:00")]
        for number in range(12):
            lines += [begun(f"c{number}", "12:01", "bash" if number % 3 else "view"), ended(f"c{number}", "12:02", success=number % 4 > 0, code=number % 5 if number % 4 else None)]
        copy = [*lines, begun("c99", "13:00"), ended("c99", "13:01", code=1)]
        with home({ONE: [*lines, begun("c98", "12:03")], TWO: copy}) as folder:
            files = [folder / ONE, folder / TWO]
            one = "[inputs] | unique_by(.id) | map(select(.type == %s)) | "
            made = json.loads(jq(one % '"tool.execution_start"' + "group_by(.data.toolName) | map({key: .[0].data.toolName, value: length}) | from_entries", files, "-n"))
            failed = json.loads(jq(one % '"tool.execution_complete"' + "map(select(.data.success == false or (.data.shellExecution.exitCode // 0) != 0)) | length", files, "-n"))
            table = rows(folder, "calls")
            self.assertEqual({row["tool"]: row["calls"] for row in table}, made)
            self.assertEqual(total(table, "failed"), failed)
            self.assertEqual([total(table, name) for name in ("calls", "failed", "unmarked")], [14, 11, 1])

    @source("ours")
    def test_every_outcome_step_by_step(self):
        lines = [opened("one", "12:00"), begun("c1", "12:01"), begun("c2", "12:01"), begun("c3", "12:01"), begun("c4", "12:01"),
                 ended("c1", "12:02", code=0), ended("c2", "12:02", code=3), ended("c3", "12:02", success=False)]
        with home({ONE: lines}) as folder:
            (row,) = rows(folder, "calls")
            self.assertEqual(row, {"agent": "copilot", "project": "shop", "tool": "bash", "week": "2026-01-05", "calls": 4,
                                   "ok": 1, "failed": 2, "refused": 0, "stopped": 0, "not_run": 0, "unmarked": 1})
            # The last one ends without an exit code.
            save(folder, ONE, [*lines, ended("c4", "12:09")])
            (row,) = rows(folder, "calls")
            self.assertEqual([row[name] for name in ("calls", "ok", "failed", "unmarked")], [4, 2, 2, 0])

    @source("ours")
    def test_refusals_name_who_and_no_call(self):
        lines = [opened("one", "12:00"), begun("c1", "12:01"), ended("c1", "12:02"), refused("12:03", "approved"), refused("12:03", "cancelled"),
                 refused("12:03", "denied-interactively-by-user"), refused("12:04", "denied-no-approval-rule-and-could-not-request-from-user"),
                 refused("12:05", "denied-by-rules"), refused("12:06", "denied-by-permission-request-hook"), refused("12:07", "denied-by-content-exclusion-policy")]
        with home({ONE: lines, TWO: lines}) as folder:
            want = [{"agent": "copilot", "project": "shop", "tool": None, "by": by, "count": count} for by, count in (("rule", 3), ("nobody", 1), ("owner", 1))]
            self.assertEqual(rows(folder, "refusals"), want)
            self.assertIn("nobody", start(folder, "refusals", "--since", "2026-01-01", "--until", "2026-01-31").stdout)
            # They are no calls.
            self.assertEqual([(row["calls"], row["refused"]) for row in rows(folder, "calls")], [(1, 0)])
            self.assertEqual(sum(row["calls"] for row in rows(folder, "sessions")), 1)

    @source("ours")
    def test_a_copied_session_counts_once(self):
        origin = [*family(), used("12:07", (1, 2, 3, 4)), closed("12:08", a=(1, 2, 3, 4))]
        # The copy has the ids of the records, its own session id, and sorts first.
        first = json.loads(json.dumps(origin[0]))
        first["data"]["sessionId"] = "0"
        copy = [first, *origin[1:], begun("c9", "13:00"), ended("c9", "13:01", code=1), used("13:02", (10, 20, 30, 40)), closed("13:03", a=(11, 22, 33, 44))]
        with home({ONE: origin}) as folder:
            before = rows(folder, "sessions")
            save(folder, COPILOT + "0/events.jsonl", copy)
            table = {row["session"]: (row["parent"], row["calls"]) for row in rows(folder, "sessions")}
            self.assertEqual(table, {**{row["session"]: (row["parent"], row["calls"]) for row in before}, "0": (None, 1)})
            self.assertEqual([total(rows(folder, "calls"), name) for name in ("calls", "ok", "failed")], [4, 3, 1])
            self.assertEqual(tokens(folder), {"2026-01-10": [11, 22, 33, 44]})

    @source("ours")
    def test_broken_lines_are_told_and_skipped(self):
        bad = [b"\n", b'{"type":"tool.exec\n', b"[1]\n", {**begun("x1", "12:01"), "timestamp": "soon"}, {**begun("x2", "12:01"), "data": None}, event("session.usage_record", "12:01", usage=[1])]
        last = json.dumps(ended("c1", "12:02")).encode()
        with home({ONE: [opened("one", "12:00"), *bad, begun("c1", "12:01"), last[:40]], TWO: []}) as folder:
            said = friction(folder, "calls")
            self.assertEqual([total(said["rows"], name) for name in ("calls", "unmarked")], [1, 1])
            self.assertEqual([(note["file"], note["line"]) for note in said["notes"]], [(ONE, line) for line in (3, 4, 5, 6, 7, 9)])
            save(folder, ONE, [opened("one", "12:00"), begun("c1", "12:01"), last + b"\n"])
            said = friction(folder, "calls")
            self.assertEqual((total(said["rows"], "ok"), said["notes"]), (1, []))
