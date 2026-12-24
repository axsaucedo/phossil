"""Sessions, calls, refusals and tokens of Claude Code, against other programs, published data and planted answers."""
import collections
import datetime
import json
import os
import subprocess
import unittest

from helper import P, answer, ccusage, friction, home, jq, published, result, rows, save, source, start, tokens, total, typed

FLAGGED = ("failed", "refused", "stopped", "not_run")
AUTUMN = ("--since", "2026-09-01", "--until", "2026-11-30")


class Tokens(unittest.TestCase):
    @source("program")
    def test_a_growing_answer_its_copy_and_its_subagents_equal_ccusage(self):
        first = answer("12:00", (10, 1, 1000, 10000), name="m1")
        with home({P + "s1.jsonl": [typed("hello", "11:59"), first]}) as folder:
            self.assertEqual(tokens(folder), ccusage(folder))
            # The same answer is written again with more output, then in full.
            grown = [answer("12:01", (10, n, 1000, 10000), name="m1") for n in (60, 100, 100)]
            save(folder, P + "s1.jsonl", [typed("hello", "11:59"), first, *grown])
            self.assertEqual(tokens(folder), ccusage(folder))
            self.assertEqual(tokens(folder), {"2026-01-10": [10, 100, 1000, 10000]})
            # The session goes on in a second file that starts with a copy.
            save(folder, P + "s2.jsonl", [{**row, "sessionId": "s2"} for row in (first, *grown)] + [answer("13:00", (1, 2, 3, 4), session="s2")])
            self.assertEqual(tokens(folder), ccusage(folder))
            # Subagents, one of them in a workflow.
            save(folder, P + "s1/subagents/agent-a.jsonl", [answer("12:10", (5, 6, 7, 8), isSidechain=True)])
            save(folder, P + "s1/subagents/workflows/w/agent-b.jsonl", [answer("12:11", (50, 60, 70, 80), isSidechain=True)])
            self.assertEqual(tokens(folder), ccusage(folder))
            self.assertEqual(tokens(folder), {"2026-01-10": [66, 168, 1080, 10092]})

    @source("program")
    def test_the_day_border_follows_the_time_zone_as_in_ccusage(self):
        late = [answer("22:59", (1, 10, 0, 0), name="m1"), answer("23:01", (2, 20, 0, 0), name="m2"),
                # Grows over midnight in Berlin: the largest record says the day.
                answer("22:58", (4, 1, 0, 0), name="m3"), answer("23:02", (4, 40, 0, 0), name="m3"),
                # Equal on both sides: the first record says the day.
                answer("22:57", (8, 80, 0, 0), name="m4"), answer("23:03", (8, 80, 0, 0), name="m4")]
        with home({P + "s1.jsonl": late}) as folder:
            for tz, days in (("Europe/Berlin", 2), ("UTC", 1), ("Pacific/Auckland", 1)):
                self.assertEqual(tokens(folder, tz=tz), ccusage(folder, tz=tz), tz)
                self.assertEqual(len(tokens(folder, tz=tz)), days, tz)


class Sessions(unittest.TestCase):
    @source("program")
    def test_every_published_session_file_is_found(self):
        with published() as folder:
            found = subprocess.run(["/usr/bin/find", ".claude", "-name", "*.jsonl"], cwd=folder, capture_output=True, text=True, check=True).stdout.split()
            table = rows(folder, "sessions", *AUTUMN)
            self.assertEqual(sorted(row["file"] for row in table), sorted(found))
            # A subagent carries the id of the session that started it.
            links = json.loads(jq('[inputs | select(.isSidechain == true) | .sessionId] | unique', [folder / f for f in found], "-n"))
            self.assertEqual(sorted(row["parent"] for row in table if row["parent"]), links)
            times = json.loads(jq('reduce (inputs | select(.timestamp)) as $r ({}; .[input_filename] += [$r.timestamp[:19] + "Z" | fromdate]) | map_values([min, max])',
                                  [folder / f for f in found], "-n"))
            ours = {str(folder / row["file"]): [datetime.datetime.fromisoformat(row[name]).timestamp() for name in ("start", "end")] for row in table}
            self.assertEqual(ours, times)

    @source("data")
    def test_the_published_counts_of_sessions_and_calls(self):
        # The published scan of each set opens with "13 sessions, 172 tool calls" and "12 sessions, 173 tool calls".
        with published() as folder:
            for project, sessions, calls in (("ferrydesk", 13, 172), ("tidewater", 12, 173)):
                table = rows(folder, "sessions", *AUTUMN, "--project", project)
                self.assertEqual(sum(row["parent"] is None for row in table), sessions)
                self.assertEqual(total(table, "calls"), calls)
                self.assertEqual(total(rows(folder, "calls", *AUTUMN, "--project", project), "calls"), calls)

    @source("ours")
    def test_parents_by_their_links(self):
        launch = [answer("12:00", calls=[("t1", "Agent")]), result("t1", "12:30")]
        child = [answer("12:05", calls=[("t2", "Agent")], isSidechain=True), result("t2", "12:20", isSidechain=True)]
        grandchild = [answer("12:06", calls=[("t3", "Read")], isSidechain=True), result("t3", "12:07", isSidechain=True)]
        with home({P + "s1.jsonl": launch, P + "s1/subagents/agent-a.jsonl": child, P + "s1/subagents/agent-b.jsonl": grandchild}) as folder:
            base = folder / ".claude/projects" / P / "s1/subagents"
            (base / "agent-a.meta.json").write_text('{"toolUseId":"t1"}')
            (base / "agent-b.meta.json").write_text('{"toolUseId":"t2","parentAgentId":"a"}')
            want = {"s1": None, "a": "s1", "b": "a"}
            self.assertEqual({row["session"]: row["parent"] for row in rows(folder, "sessions")}, want)
            # The files of the subagents are copied under a later session, whose folder sorts first.
            save(folder, P + "r9.jsonl", [answer("14:00", session="r9")])
            save(folder, P + "r9/subagents/agent-a.jsonl", child)
            save(folder, P + "r9/subagents/agent-b.jsonl", grandchild)
            table = rows(folder, "sessions")
            self.assertEqual({row["session"]: row["parent"] for row in table}, {**want, "r9": None})
            self.assertEqual(len(table), 4)
            self.assertEqual({row["session"]: row["calls"] for row in table}, {"s1": 1, "a": 1, "b": 1, "r9": 0})

    @source("ours")
    def test_a_fork_does_not_take_the_calls_of_its_origin(self):
        origin = [typed("hello", "12:00", session="s9"), answer("12:01", calls=[("t1", "Bash")], session="s9"), result("t1", "12:02", session="s9", error=True)]
        fork = [{**row, "sessionId": "f1", "forkedFrom": {"sessionId": "s9", "messageUuid": row["uuid"]}} for row in origin]
        fork += [answer("13:00", calls=[("t2", "Bash")], session="f1"), result("t2", "13:01", session="f1")]
        with home({P + "s9.jsonl": origin, P + "f1.jsonl": fork}) as folder:
            self.assertEqual({row["session"]: row["calls"] for row in rows(folder, "sessions")}, {"s9": 1, "f1": 1})
            table = rows(folder, "calls")
            self.assertEqual([total(table, name) for name in ("calls", "ok", "failed")], [2, 1, 1])


    @source("ours")
    def test_of_two_files_with_one_start_the_one_that_ends_first_is_the_origin(self):
        origin = [typed("hello", "12:00", session="z"), answer("12:01", calls=[("t1", "Bash")], session="z"), result("t1", "12:02", session="z")]
        # Nothing in the copy says that it is one, and its file sorts first.
        copy = [{**row, "sessionId": "a"} for row in origin]
        with home({P + "z.jsonl": origin, P + "a.jsonl": [*copy, answer("13:00", calls=[("t2", "Bash")], session="a")]}) as folder:
            self.assertEqual({row["session"]: row["calls"] for row in rows(folder, "sessions")}, {"z": 1, "a": 1})
            # The origin goes on for longer than the copy.
            save(folder, P + "z.jsonl", [*origin, answer("14:00", calls=[("t3", "Bash")], session="z")])
            self.assertEqual({row["session"]: row["calls"] for row in rows(folder, "sessions")}, {"z": 1, "a": 2})

    @source("ours")
    def test_a_session_is_listed_for_any_dated_record(self):
        note = {"type": "system", "uuid": "n1", "timestamp": "2026-01-12T12:00:00.000Z", "sessionId": "s1", "subtype": "local_command", "content": "x"}
        with home({P + "s1.jsonl": [typed("hello", "12:00"), {"type": "ai-title", "sessionId": "s1", "aiTitle": "x"}, note]}) as folder:
            for day, count in (("2026-01-10", 1), ("2026-01-11", 0), ("2026-01-12", 1)):
                self.assertEqual(len(rows(folder, "sessions", "--since", day, "--until", day)), count, day)
            (row,) = rows(folder, "sessions")
            self.assertEqual((row["start"], row["end"], row["project"]), ("2026-01-10T13:00:00+01:00", "2026-01-12T13:00:00+01:00", "shop"))


class Calls(unittest.TestCase):
    @source("program")
    def test_the_raw_error_flag_counted_by_jq(self):
        with published() as folder:
            # The published set has no copies, so one whole file is copied as a resumed session would.
            original = sorted((folder / ".claude/projects/-work-ferrydesk").glob("*.jsonl"))[0]
            (original.parent / "copy.jsonl").write_bytes(original.read_bytes())
            files = sorted(folder.rglob("*.jsonl"))
            flags = json.loads(jq('[inputs | select(.message.content | type == "array") | .message.content[] | select(.is_error == true) | .tool_use_id] | unique | length', files, "-n"))
            made = json.loads(jq('[inputs | select(.message.content | type == "array") | .message.content[] | select(.type == "tool_use") | {id, name}] | unique_by(.id) | group_by(.name) | map({key: .[0].name, value: length}) | from_entries', files, "-n"))
            table = rows(folder, "calls", *AUTUMN)
            self.assertEqual(total(table, *FLAGGED), flags)
            self.assertGreater(flags, 40)
            by_tool = collections.Counter()
            for row in table:
                by_tool[row["tool"]] += row["calls"]
            self.assertEqual(by_tool, made)

    @source("ours")
    def test_every_outcome_and_who_refused(self):
        kinds = [("permission-rule", "rule"), ("automode-blocked", "classifier"), ("automode-unavailable", "nobody"), ("user-rejected", "owner")]
        ended = [dict(denial=kind, error=True) for kind, _ in kinds]
        ended += [dict(denial="interrupted", error=True), dict(denial="cancelled", error=True)]
        ended += [dict(text=text, error=True) for text in ("This call has not run, a message came first", "<tool_use_error>This code was not run</tool_use_error>",
                                                           "<tool_use_error>Blocked: sleep 60</tool_use_error>")]
        ended += [dict(text="Exit code 1\nThis call has not run", error=True), dict(text="Error: it says so, but no flag is set")]
        lines = [answer("12:00", calls=[(f"t{n}", "Bash") for n in range(len(ended) + 1)])]
        lines += [result(f"t{n}", "12:01", **how) for n, how in enumerate(ended)]
        with home({P + "s1.jsonl": lines}) as folder:
            (row,) = rows(folder, "calls")
            self.assertEqual(row, {"agent": "claude", "project": "shop", "tool": "Bash", "week": "2026-01-05", "calls": 12,
                                   "ok": 1, "failed": 1, "refused": 4, "stopped": 2, "not_run": 3, "unmarked": 1})
            who = rows(folder, "refusals")
            self.assertEqual({row["by"]: row["count"] for row in who}, {by: 1 for _, by in kinds})
            self.assertEqual({(row["agent"], row["project"], row["tool"]) for row in who}, {("claude", "shop", "Bash")})
            # The last call gets its result, and one more rule says no.
            lines += [result("t11", "12:02"), answer("12:03", calls=[("t12", "Bash")]), result("t12", "12:04", error=True, denial="permission-rule")]
            save(folder, P + "s1.jsonl", lines)
            (row,) = rows(folder, "calls")
            self.assertEqual([row[name] for name in ("calls", "ok", "refused", "unmarked")], [13, 2, 5, 0])
            self.assertEqual({row["by"]: row["count"] for row in rows(folder, "refusals")}["rule"], 2)

    @source("ours")
    def test_an_older_file_says_the_no_of_the_owner_in_words(self):
        said = ["The user doesn't want to proceed with this tool use. The tool use was rejected", "The user doesn't want to take this action right now. STOP"]
        ended = [(text, True) for text in said] + [(said[0], False), ("Exit code 1\n" + said[0], True), ("The user is not here", True)]
        lines = [answer("12:00", calls=[(f"t{n}", "Bash") for n in range(len(ended))])] + [result(f"t{n}", "12:01", text, error=flag) for n, (text, flag) in enumerate(ended)]
        with home({P + "s1.jsonl": lines}) as folder:
            (row,) = rows(folder, "calls")
            self.assertEqual([row[name] for name in ("calls", "ok", "failed", "refused")], [5, 1, 2, 2])
            self.assertEqual([(row["by"], row["count"]) for row in rows(folder, "refusals")], [("owner", 2)])
            # A newer file has the field, and the field decides.
            save(folder, P + "s1.jsonl", [*lines, answer("12:02", calls=[("t9", "Bash")]), result("t9", "12:03", said[0], error=True, denial="interrupted")])
            (row,) = rows(folder, "calls")
            self.assertEqual([row[name] for name in ("calls", "refused", "stopped")], [6, 2, 1])

    @source("ours")
    def test_calls_made_inside_a_script_count_and_cost_nothing_more(self):
        inner = dict(message={"model": "<synthetic>"}, ranByToolUseId="t1")
        lines = [answer("12:00", (10, 100, 0, 0), [("t1", "REPL")]),
                 answer("12:01", calls=[("t2", "Bash")], **inner), result("t2", "12:02", error=True),
                 answer("12:03", calls=[("t3", "Read")], **inner), result("t3", "12:04"), result("t1", "12:05")]
        with home({P + "s1.jsonl": lines}) as folder:
            self.assertEqual({row["tool"]: (row["calls"], row["failed"]) for row in rows(folder, "calls")}, {"REPL": (1, 0), "Bash": (1, 1), "Read": (1, 0)})
            self.assertEqual(tokens(folder), {"2026-01-10": [10, 100, 0, 0]})

    @source("ours")
    def test_order_of_lines_does_not_matter(self):
        lines = [typed("hello", "12:00"), answer("12:01", (1, 2, 3, 4), [("t1", "Bash")]), result("t1", "12:02", error=True),
                 answer("12:03", (5, 6, 7, 8), [("t2", "Edit")]), result("t2", "12:09")]
        with home({P + "s1.jsonl": lines}) as folder:
            want = [rows(folder, name) for name in ("sessions", "calls", "tokens")]
            self.assertEqual([total(want[1], "calls"), total(want[1], "failed"), len(want[2])], [2, 1, 1])
            save(folder, P + "s1.jsonl", [lines[n] for n in (4, 2, 0, 3, 1)])
            self.assertEqual([rows(folder, name) for name in ("sessions", "calls", "tokens")], want)

    @source("ours")
    def test_broken_lines_are_told_and_skipped(self):
        good = [answer("12:00", calls=[("t1", "Bash")]), result("t1", "12:01")]
        bad = [b"\n", b'{"type":"assistant","mess\n', b"\xff\xfe\n", b"[1, 2]\n", b"\x00\x00\n",
               json.dumps({**good[0], "uuid": "x1", "timestamp": "soon"}).encode() + b"\n",
               json.dumps({**good[0], "uuid": "x2", "message": None}).encode() + b"\n"]
        last = json.dumps(answer("12:03", calls=[("t2", "Bash")])).encode()
        with home({P + "s1.jsonl": [good[0], *bad, good[1], last[:60]], P + "empty.jsonl": []}) as folder:
            told = friction(folder, "calls")
            self.assertEqual([total(told["rows"], name) for name in ("calls", "ok")], [1, 1])
            name = ".claude/projects/" + P + "s1.jsonl"
            self.assertEqual([(note["file"], note["line"]) for note in told["notes"]], [(name, n) for n in (3, 4, 5, 6, 7, 8, 10)])
            self.assertTrue(all(note["error"].isidentifier() for note in told["notes"]))
            self.assertIn("7", start(folder, "calls", "--since", "2026-01-01", "--until", "2026-01-31").stdout)
            # The agent finishes the last line.
            save(folder, P + "s1.jsonl", [good[0], *bad, good[1], last + b"\n"])
            told = friction(folder, "calls")
            self.assertEqual([total(told["rows"], "calls"), len(told["notes"])], [2, 6])


class Period(unittest.TestCase):
    @source("ours")
    def test_days_weeks_projects_and_agents(self):
        tree = "/work/shop/.github/worktrees/fix-1/src"
        # 22:30 UTC on Sunday the 11th is still Sunday in Berlin, 23:30 is Monday.
        lines = [answer("2026-01-11T22:30:00.000Z", (1, 1, 0, 0), [("t1", "Bash")]), result("t1", "2026-01-11T23:10:00.000Z"),
                 answer("2026-01-11T23:30:00.000Z", (2, 2, 0, 0), [("t2", "Bash")], cwd=tree), result("t2", "2026-01-11T23:31:00.000Z", cwd=tree)]
        other = [answer("2026-01-12T12:00:00.000Z", (4, 4, 0, 0), [("t3", "Read")], session="s2", cwd="/work/yard/.claude/worktrees/x"), result("t3", "2026-01-12T12:01:00.000Z")]
        with home({P + "s1.jsonl": lines, "-work-yard/s2.jsonl": other}) as folder:
            table = rows(folder, "calls")
            self.assertEqual({(row["project"], row["week"], row["calls"]) for row in table}, {("shop", "2026-01-05", 1), ("shop", "2026-01-12", 1), ("yard", "2026-01-12", 1)})
            sunday = ("--since", "2026-01-11", "--until", "2026-01-11")
            self.assertEqual(total(rows(folder, "calls", *sunday), "calls"), 1)
            self.assertEqual(friction(folder, "calls", *sunday)["period"], {"since": "2026-01-11", "until": "2026-01-11"})
            self.assertEqual(rows(folder, *sunday, "calls"), rows(folder, "calls", *sunday))
            self.assertEqual(friction(folder, "calls", "--until", "2026-01-12", "--days", "2")["period"], {"since": "2026-01-11", "until": "2026-01-12"})
            self.assertEqual({row["session"]: row["calls"] for row in rows(folder, "sessions", *sunday)}, {"s1": 1})
            self.assertEqual(tokens(folder, "--project", "yard"), {"2026-01-12": [4, 4, 0, 0]})
            self.assertEqual([row["session"] for row in rows(folder, "sessions", "--project", "yard")], ["s2"])
            self.assertEqual(rows(folder, "calls", "--agent", "codex"), [])
            self.assertEqual(rows(folder, "calls", "--agent", "claude"), table)
            # A file last changed before the period is not opened.
            path = save(folder, "-work-yard/s2.jsonl", [*other, b"not json\n"])
            self.assertEqual(len(friction(folder, "calls")["notes"]), 1)
            os.utime(path, (0, 0))
            self.assertEqual(friction(folder, "calls")["notes"], [])

    @source("ours")
    def test_nothing_there_gives_empty_tables(self):
        with home() as folder:
            (folder / ".gemini").mkdir()
            for command in ("sessions", "calls", "refusals", "tokens"):
                told = friction(folder, command)
                self.assertEqual((told["rows"], told["notes"]), ([], []))
                self.assertEqual(start(folder, command).returncode, 0)
                self.assertEqual(rows(folder, command, "--agent", "copilot"), [])

    @source("ours")
    def test_a_wrong_argument_ends_with_code_2(self):
        with home() as folder:
            for wrong in (["dance"], [], ["calls", "--since", "yesterday"], ["calls", "--days", "0"], ["calls", "--agent", "gemini"],
                          ["calls", "--since", "2026-01-02", "--until", "2026-01-01"], ["calls", "--days", "7", "--since", "2026-01-01"], ["calls", "--since=2026-01-01", "--days=14"]):
                done = start(folder, *wrong)
                self.assertEqual((done.returncode, done.stdout), (2, ""), wrong)
            for place in (folder / "missing", save(folder, "s1.jsonl", [])):
                done = start(place, "calls")
                self.assertEqual((done.returncode, done.stdout), (2, ""))
