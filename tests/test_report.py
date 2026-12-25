"""compare and report, against jq, the published keys, planted answers and the commands they are made of."""
import json
import re
import shlex
import subprocess
import sys
import unittest

from helper import (CODEX, COPILOT, P, ROOT, answer, begun, command, ended, friction, home, jq, meta, opened, published, result, rows, source, start, typed, used)

COMMANDS = ("sessions", "calls", "refusals", "waiting", "tokens", "groups")
AUTUMN = ("--since", "2026-09-01", "--until", "2026-11-30")
JANUARY = ("--since", "2026-01-01", "--until", "2026-01-31")
WEEKS = ("--before", "2026-01-05..2026-01-11", "--after", "2026-01-12..2026-01-18")


def tries(day, runs, bad):
    """A session on this day of January: each command runs once, and those in bad fail."""
    lines = []
    for number, run in enumerate(runs):
        at, call = f"2026-01-{day:02}T12:{number:02}:00.000Z", f"d{day}n{number}{run}"
        lines += [answer(at, (1, 10, 0, 0), [(call, "Bash", {"command": run})]), result(call, at, error=run in bad)]
    return lines


def renamed(lines, name):
    """The same session under another name, with calls and records of its own."""
    return json.loads(json.dumps(lines).replace('"uuid": "', f'"uuid": "{name}').replace('"id": "', f'"id": "{name}').replace('"tool_use_id": "', f'"tool_use_id": "{name}'))


def two_weeks():
    """4 sessions and then 10. make test fails in 2 of 4 and then in 3 of 10, once and then twice each time."""
    files = {f"{P}b{n}.jsonl": renamed(tries(6, ["make test", "make old"], ["make test"] * (n < 2) + ["make old"] * (n < 1)), f"b{n}") for n in range(4)}
    files |= {f"{P}a{n}.jsonl": renamed(tries(13, ["make test", "git status", "make test", "make new"], ["make test"] * (n < 3) + ["make new"] * (n < 8)), f"a{n}") for n in range(10)}
    # A subagent is part of its session, not one more.
    return files | {P + "a0/subagents/agent-x.jsonl": renamed(tries(13, ["make new"], ["make new"]), "x")}


def compared(folder, *args):
    said = json.loads(start(folder, "compare", *(args or WEEKS), "--json").stdout)
    return {row["target"]: row for row in said["rows"]}, said


def side(sessions, events, per_100):
    return {"sessions": sessions, "events": events, "per_100": per_100}


class Compare(unittest.TestCase):
    @source("ours")
    def test_the_rate_falls_while_the_count_rises(self):
        with home(two_weeks()) as folder:
            table, said = compared(folder)
            self.assertEqual(said["period"], {"before": {"since": "2026-01-05", "until": "2026-01-11"}, "after": {"since": "2026-01-12", "until": "2026-01-18"}})
            self.assertEqual((table["make test"]["before"], table["make test"]["after"]), (side(2, 2, 50), side(3, 6, 30)))
            # A side without the group holds zeros.
            self.assertEqual((table["make new"]["before"], table["make new"]["after"]), (side(0, 0, 0), side(8, 9, 80)))
            self.assertEqual((table["make old"]["before"], table["make old"]["after"]), (side(1, 1, 25), side(0, 0, 0)))
            # The largest change comes first, up or down.
            self.assertEqual(list(table), ["make new", "make old", "make test"])
            self.assertEqual(set(said["rows"][0]), {"id", "kind", "target", "before", "after"})
            self.assertEqual({row["target"]: row["id"] for row in rows(folder, "groups")}, {name: row["id"] for name, row in table.items()})
            page = start(folder, "compare", *WEEKS).stdout
            self.assertRegex(page, r"make test .*50\.00 +30\.00 +-20\.00")
            self.assertRegex(page, r"make new .*0\.00 +80\.00 +\+80\.00")
            for words in ("2026-01-05 to 2026-01-11: 4 main sessions", "2026-01-12 to 2026-01-18: 10 main sessions", "per 100"):
                self.assertIn(words, page)

    @source("ours")
    def test_a_period_without_sessions(self):
        with home(two_weeks()) as folder:
            table, said = compared(folder, "--before", "2026-01-05..2026-01-11", "--after", "2026-02-01..2026-02-07")
            self.assertEqual([row["after"] for row in table.values()], [side(0, 0, 0)] * 2)
            # Zeros of an empty period are no improvement, and the page says so.
            self.assertIn("no sessions", start(folder, "compare", "--before", "2026-01-05..2026-01-11", "--after", "2026-02-01..2026-02-07").stdout)
            self.assertNotIn("no sessions", start(folder, "compare", *WEEKS).stdout)

    @source("ours")
    def test_agent_and_project(self):
        files = two_weeks() | {P + "other.jsonl": [{**line, "cwd": "/work/other"} for line in renamed(tries(6, ["go vet"], ["go vet"]), "o")],
                               CODEX + "a.jsonl": [meta("a", "12:00"), command("e1", "12:01", "failed", 1, run="make old")]}
        with home(files) as folder:
            self.assertEqual(compared(folder)[0]["make old"]["before"], side(2, 2, 100 * 2 / 6))
            self.assertEqual(compared(folder, *WEEKS, "--agent", "codex")[0], {"make old": {**compared(folder)[0]["make old"], "before": side(1, 1, 100)}})
            table = compared(folder, "--project=shop", *WEEKS)[0]
            self.assertEqual(table["make old"]["before"], side(2, 2, 40))
            self.assertNotIn("go vet", table)

    @source("ours")
    def test_the_ways_to_call_it(self):
        with home(two_weeks()) as folder:
            want = start(folder, "compare", *WEEKS, "--json").stdout
            before, after = WEEKS[1], WEEKS[3]
            for args in (["--after", after, "--json", "--before", before, "compare"], ["--json", "--before=" + before, "compare", "--after=" + after]):
                self.assertEqual(start(folder, *args).stdout, want, args)
            for wrong in ([], ["--before", before], ["--after", after], ["--before", "2026-01-05", "--after", after], ["--before", "2026-01-11..2026-01-05", "--after", after],
                          ["--before", "a..b", "--after", after], ["--before", "..", "--after", after], ["--before", "2026-01-05..2026-01-06..2026-01-07", "--after", after],
                          [*WEEKS, "--days", "7"], [*WEEKS, "--since", "2026-01-01"], [*WEEKS, "--until", "2026-01-31"], [*WEEKS, "0a1b2c3d"], [*WEEKS, "--signal", "failed"]):
                done = start(folder, "compare", *wrong)
                self.assertEqual((done.returncode, done.stdout), (2, ""), wrong)
            for other in ("groups", "report"):
                self.assertEqual(start(folder, other, *WEEKS).returncode, 2)

    @source("program")
    def test_the_rate_on_the_published_sets(self):
        # The main sessions of a period come from jq. The files of subagents lie deeper.
        days = 'fromjson? | select(.timestamp) | [input_filename, .timestamp[:10]]'
        with published() as folder:
            lines = [json.loads(line) for line in jq(days, sorted((folder / ".claude/projects").glob("*/*.jsonl")), "-R", "-c").splitlines()]
            spans = ("2026-10-01", "2026-10-14"), ("2026-10-15", "2026-11-30")
            said = json.loads(start(folder, "compare", "--json", *(word for name, span in zip(("--before", "--after"), spans) for word in (name, "..".join(span))), tz="UTC").stdout)
            for name, (first, last) in zip(("before", "after"), spans):
                there = {file for file, day in lines if first <= day <= last}
                self.assertGreater(len(there), 0)
                for row in said["rows"]:
                    self.assertAlmostEqual(row[name]["per_100"], 100 * row[name]["sessions"] / len(there))
                found = rows(folder, "groups", "--since", first, "--until", last, tz="UTC")
                self.assertEqual({row["id"]: side(row["sessions"], row["events"], 0) for row in found},
                                 {row["id"]: {**row[name], "per_100": 0} for row in said["rows"] if row[name]["events"]})


class Report(unittest.TestCase):
    def same(self, folder, *args):
        """The JSON of report, after a look that it equals each command."""
        said = friction(folder, "report", *args)
        self.assertEqual(set(said), {"period", "notes", *COMMANDS})
        for name in COMMANDS:
            one = friction(folder, name, *args)
            self.assertEqual((said[name], said["period"]), (one["rows"], one["period"]), name)
        self.assertEqual(said["notes"], one["notes"])
        return said

    def page(self, folder, *args):
        done = start(folder, "report", *args)
        self.assertEqual((done.returncode, done.stderr), (0, ""))
        *lines, last = done.stdout.splitlines()
        self.assertLess(len(lines), 60)
        # The last line is there to be copied. The others have to fit a wide window.
        self.assertLessEqual(max(map(len, lines), default=0), 170)
        return done.stdout

    def mixed(self):
        """A session of each agent with failures, a streak, a refusal, a correction, waiting and tokens."""
        claude = [typed("go", "11:00"), *tries(10, ["make test"] * 3, ["make test"]), answer("13:00", (1, 5, 0, 0), [("s1", "Bash", {"command": "sleep 600"})]), result("s1", "13:30"),
                  answer("14:00", calls=[("e1", "Edit", {"file_path": "/work/shop/a.py"})]), result("e1", "14:01", "no", error=True, denial="user-rejected"), typed("no, not there", "14:02"),
                  b"{broken\n"]
        copilot = [opened("one", "12:00"), begun("c1", "12:01", arguments={"command": "make test"}), ended("c1", "12:02", code=1), used("12:03", (1, 7, 0, 0))]
        codex = [meta("a", "12:00"), command("x1", "12:01", "failed", 1, run="go vet")]
        return {P + "s1.jsonl": claude, COPILOT + "one/events.jsonl": copilot, CODEX + "a.jsonl": codex}

    @source("ours")
    def test_it_equals_the_commands_it_is_made_of(self):
        with home(self.mixed()) as folder:
            for args in ((), ("--agent", "copilot"), ("--project", "shop"), ("--project", "none"), ("--since=2026-01-10", "--until=2026-01-10")):
                said = self.same(folder, *(args or JANUARY), *(JANUARY if args and "--since" not in args[0] else ()))
            self.assertEqual(len(said["sessions"]), 3)
            want = start(folder, "report", *JANUARY, "--json").stdout
            self.assertEqual(start(folder, "--json", "--until=2026-01-31", "report", "--since=2026-01-01").stdout, want)

    @source("ours")
    def test_the_page(self):
        with home(self.mixed()) as folder:
            page = self.page(folder, *JANUARY)
            table = {row["target"]: row for row in rows(folder, "groups")}
            # What only waits is in the part on waiting, and not among the groups that lead.
            places = [page.index(table[name]["id"]) for name in ("make test", "shop/a.py", "go vet")]
            self.assertEqual(places, sorted(places))
            self.assertNotIn(table["sleep"]["id"], page)
            for words in ("sleep 0.50", "refused", "streak", "corrected", "estimate", "upper bound", "1 record", "--text"):
                self.assertIn(words, page)

    @source("ours")
    def test_its_last_line_opens_the_evidence(self):
        with home(self.mixed()) as folder:
            # A person copies the line, so it holds the same filters. The home is the one of start().
            last = self.page(folder, *JANUARY, "--project", "shop").splitlines()[-1].strip()
            self.assertTrue(last.startswith("make run ARGS="), last)
            args = shlex.split(shlex.split(last)[2].removeprefix("ARGS="))
            self.assertEqual(args[args.index("--project") + 1], "shop")
            self.assertEqual(args[args.index("--home") + 1], str(folder))
            done = subprocess.run(["/usr/bin/make", "-s", "-C", str(ROOT), *shlex.split(last)[2:], "run"], capture_output=True, text=True, timeout=120)
            self.assertEqual(done.returncode, 0)
            self.assertIn("failed  s1", done.stdout)

    @source("ours")
    def test_more_groups_than_fit(self):
        files = {f"{P}m{n}.jsonl": renamed(tries(10, [f"tool{k}" for k in range(n, 50)], [f"tool{k}" for k in range(50)]), f"m{n}") for n in range(0, 50, 10)}
        # One group has a long name, and most signals and causes there are.
        far = "/work/shop/" + "deep/" * 40 + "a.py"
        files[P + "far.jsonl"] = [typed("go", "11:00")] + [line for n, text in enumerate(("timed out", "syntax error", "permission denied", "no such file"))
                                                           for line in (answer(f"12:0{n}", calls=[(f"f{n}", "Edit", {"file_path": far})]), result(f"f{n}", f"12:0{n}", text, error=True), typed("no", f"12:0{n}"))]
        files |= {f"{P}more{n}.jsonl": [answer("12:00", calls=[(f"g{n}", "Edit", {"file_path": far})]), result(f"g{n}", "12:01", error=True, denial="permission-rule")] for n in range(6)}
        with home(files | self.mixed()) as folder:
            table = [row for row in rows(folder, "groups") if set(row["signals"]) != {"waiting"}]
            page = self.page(folder, *JANUARY)
            shown = [row["id"] in page for row in table]
            self.assertGreaterEqual(sum(shown), 15)
            # They are the first ones, and the page says how many are left.
            self.assertEqual(shown, sorted(shown, reverse=True))
            self.assertIn(f"{len(table) - sum(shown)} more", page)

    @source("ours")
    def test_nothing_there(self):
        with home() as folder:
            for args in (("report", *JANUARY), ("compare", *WEEKS)):
                done = start(folder, *args)
                self.assertEqual((done.returncode, done.stderr), (0, ""))
                self.assertIn("nothing found", done.stdout)
            self.assertEqual({name: self.same(folder, *JANUARY)[name] for name in COMMANDS}, {name: [] for name in COMMANDS})
            self.assertEqual(compared(folder)[1]["rows"], [])

    @source("ours")
    def test_a_home_with_one_agent_only(self):
        for name, lines in self.mixed().items():
            with home({name: lines}) as folder:
                self.same(folder, *JANUARY)
                self.assertIn("make test" if "codex" not in name else "go vet", self.page(folder, *JANUARY))

    @source("ours")
    def test_output_into_head(self):
        with home(self.mixed()) as folder:
            for args in (("report", *JANUARY), ("report", "--json", *JANUARY), ("compare", *WEEKS)):
                # The reader is gone before the first byte comes.
                run = 'exec 3>&1; { "$@"; echo "exit $?" >&3; } | true'
                done = subprocess.run(["/bin/bash", "-c", run, "x", sys.executable, "-B", "-m", "friction", *args, "--home", str(folder)],
                                      env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(ROOT / "src")}, capture_output=True, text=True, timeout=120)
                self.assertEqual((done.stdout, done.stderr), ("exit 0\n", ""), args)

    @source("ours")
    def test_wrong_ways_to_call_it(self):
        with home() as folder:
            for wrong in (["0a1b2c3d"], ["--text"], ["--signal", "failed"], ["--days", "7", "--since", "2026-01-01"], ["--since", "2026-01-02", "--until", "2026-01-01"]):
                done = start(folder, "report", *wrong)
                self.assertEqual((done.returncode, done.stdout), (2, ""), wrong)

    @source("ours")
    def test_the_examples_in_the_readme(self):
        examples = re.findall(r'^\| `make run ARGS="(.*?)"`', (ROOT / "docs/friction.md").read_text(), re.M)
        self.assertEqual({example.split()[0] for example in examples}, {*COMMANDS, "show", "report", "compare"})
        with home(two_weeks() | self.mixed()) as folder:
            for example in examples:
                # The id is of a group in January, and the example speaks of the last days.
                done = start(folder, *shlex.split(example), *(JANUARY if example.startswith("show") else ()))
                self.assertEqual((done.returncode, done.stderr), (0, ""), example)

    @source("program")
    def test_the_first_line_equals_jq(self):
        count = '[inputs | fromjson? | select(.type == "user" or .type == "assistant") | .message.content | arrays | .[]] | [(map(select(.type == "tool_use")) | length), (map(select(.is_error == true)) | length)]'
        with published() as folder:
            calls, flags = json.loads(jq(count, sorted((folder / ".claude/projects").rglob("*.jsonl")), "-n", "-R", "-c"))
            said = re.search(r"([\d,]+) calls, ([\d,]+) failed, ([\d,]+) refused", self.page(folder, *AUTUMN))
            made, failed, refused = (int(number.replace(",", "")) for number in said.groups())
            self.assertEqual((made, failed + refused), (calls, flags))

    @source("data")
    def test_the_problems_of_the_keys_are_on_the_page(self):
        # The same targets as in test_groups.py, where each is tied to the sessions that the key names.
        with published() as folder:
            for project, targets in (("tidewater", ("generated.py", "pytest", "qc.py", "test_noaa_client.py", "make test-all")),
                                     ("ferrydesk", ("go test", "handlers.go", "make lint", "go run"))):
                page = self.page(folder, *AUTUMN, "--project", project)
                for target in targets:
                    self.assertIn(target, page)
                self.same(folder, *AUTUMN, "--project", project)
