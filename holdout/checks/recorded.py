"""Holdout checks on published sessions. An independent reader here says what each line holds.

Only the shape of the sets is used. What is planted in them is not looked at, so sets 3 and 4 stay unspent.
"""
import collections
import json
import os
import re
import shutil

from tools import HERE, TABLES, Tools, check

SETS = ("tests/keys/blind", "tests/keys/blind2", "holdout/keys/blind3", "holdout/keys/blind4")
ALL = ("--since", "2026-01-01", "--until", "2026-12-31")
NO = ("The user doesn't want to proceed", "The user doesn't want to take this action")
NOT_RUN = re.compile(r"(<tool_use_error>)?(This call has not run|This code was not run|Blocked)")


def text_of(content):
    return content if isinstance(content, str) else "\n".join(part.get("text", "") for part in content or [])


class Recorded(Tools):
    def load(self, name):
        """Places a set in a made-up home and reads it. Gives the calls by id, and what each line holds."""
        folder = os.path.join(self.home.folder, ".claude/projects/-work-set")
        shutil.rmtree(self.home.folder, ignore_errors=True)
        shutil.copytree(HERE / name / "sessions", folder)
        calls, lines, sessions = {}, {}, set()
        for where, _, names in os.walk(folder):
            for file in sorted(names):
                if not file.endswith(".jsonl"):
                    continue
                path = os.path.relpath(os.path.join(where, file), self.home.folder)
                session = file[:-6].removeprefix("agent-")
                sessions.add(session)
                with open(os.path.join(where, file), encoding="utf-8", newline="\n") as rows:
                    for number, line in enumerate(rows, 1):
                        row = json.loads(line)
                        content = (row.get("message") or {}).get("content")
                        parts = content if isinstance(content, list) else []
                        lines[path, number] = held = {"calls": [], "words": row["type"] == "user" and (isinstance(content, str) or any(p["type"] == "text" for p in parts))}
                        for part in parts:
                            if part["type"] == "tool_use":
                                calls[part["id"]] = {"tool": part["name"], "session": session, "time": row["timestamp"], "outcome": "unmarked"}
                                held["calls"].append(part["id"])
                            if part["type"] == "tool_result":
                                text = text_of(part["content"])
                                outcome = ("ok" if not part.get("is_error") else "refused" if text.startswith(NO) else "not_run" if NOT_RUN.match(text) else "failed")
                                calls[part["tool_use_id"]]["outcome"] = outcome
                                held["calls"].append(part["tool_use_id"])
        self.assertGreater(len(calls), 100, "the published set is there")
        return calls, lines, sessions

    def streaks(self, calls):
        """The first call of each streak."""
        firsts, runs = set(), collections.defaultdict(list)
        for name, call in sorted(calls.items(), key=lambda item: item[1]["time"]):
            run = runs[call["session"], call["tool"]]
            if call["outcome"] == "ok":
                run.clear()
            elif call["outcome"] == "failed":
                run.append(name)
                if len(run) == 3:
                    firsts.add(run[0])
        return firsts

    @check("data", 1, 2, 3)
    def test_published_counts(self):
        for name in SETS:
            with self.subTest(set=name):
                calls, _, sessions = self.load(name)
                self.assertEqual(sessions, {row["session"] for row in self.ask("sessions", period=ALL)}, "every session, by its id")
                got = collections.Counter()
                for row in self.ask("calls", period=ALL):
                    for outcome in ("ok", "failed", "refused", "stopped", "not_run", "unmarked"):
                        got[row["tool"], outcome] += row[outcome]
                self.assertEqual(collections.Counter((call["tool"], call["outcome"]) for call in calls.values()), +got, "calls by tool and outcome")
                refused = sum(call["outcome"] == "refused" for call in calls.values())
                self.assertEqual(refused, sum(row["count"] for row in self.ask("refusals", period=ALL) if row["by"] == "owner"), "the owner's no")

    @check("data", 4, 7, 9)
    def test_published_pointers(self):
        for name in SETS:
            with self.subTest(set=name):
                calls, lines, _ = self.load(name)
                rows = self.ask("groups", period=ALL)
                outcomes, firsts = collections.Counter(call["outcome"] for call in calls.values()), self.streaks(calls)
                self.assertEqual((outcomes["failed"], outcomes["refused"], len(firsts)), tuple(self.signals(rows, signal) for signal in ("failed", "refused", "streak")),
                                 "failed, refused and streaks")
                for row in rows:
                    self.assertEqual(row["events"], sum(row["signals"].values()), "events are signals")
                    self.assertEqual(sum(row["causes"].values()), row["signals"].get("failed", 0), "a cause for each failure")
                    self.assertTrue(row["evidence"])
                    for pointer in row["evidence"]:
                        self.assertIn((pointer["file"], pointer["line"]), lines, "the line exists")
                        held = lines[pointer["file"], pointer["line"]]
                        self.assertTrue(held["calls"] or held["words"], "the line holds a call or words of the owner")
                # A few groups are enough here, since each one starts the program.
                for group in rows[:4]:
                    shown = self.ask("show", group["id"], "--text", period=ALL)
                    self.assertEqual(collections.Counter(row["signal"] for row in shown), group["signals"], "a row for each signal")
                    for row in shown:
                        held = lines[row["file"], row["line"]]
                        if row["signal"] in ("failed", "refused"):
                            self.assertIn(row["signal"], [calls[call]["outcome"] for call in held["calls"]], "the line holds such a call")
                        elif row["signal"] == "streak":
                            self.assertTrue(firsts & set(held["calls"]), "the line holds the first call of a streak")
                        else:
                            self.assertTrue(held["calls"] or held["words"], "the line holds a call or words of the owner")
                        self.assertTrue(row["text"].strip(), "the text of the line")

    @check("data", 10, 11)
    def test_published_reports(self):
        for name in SETS[:2]:
            with self.subTest(set=name):
                calls, _, _ = self.load(name)
                whole = json.loads(self.friction("report", "--json", period=ALL))
                for table in TABLES:
                    self.assertEqual(whole[table], self.ask(table, period=ALL), "the report says the same as " + table)
                self.assertLessEqual(len(self.friction("report", period=ALL).splitlines()), 60, "lines of the page")
                days = sorted(call["time"][:10] for call in calls.values())
                middle = days[len(days) // 2]
                before, after = ("2026-01-01", middle), (middle, "2026-12-31")
                rows = self.ask("compare", "--before", "%s..%s" % before, "--after", "%s..%s" % after, period=())
                for side, (since, until) in (("before", before), ("after", after)):
                    groups = self.ask("groups", period=("--since", since, "--until", until))
                    self.assertTrue(groups, "both halves hold something")
                    self.assertEqual({(row["id"], row["sessions"], row["events"]) for row in groups},
                                     {(row["id"], row[side]["sessions"], row[side]["events"]) for row in rows if row[side]["events"]}, "compare agrees with groups, " + side)
