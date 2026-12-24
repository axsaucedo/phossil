"""What the holdout checks share: how to start friction, and how to say where an answer comes from."""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

from sessions import Home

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


class Tools(unittest.TestCase):
    maxDiff = 2000

    def setUp(self):
        (HERE / "tmp").mkdir(exist_ok=True)
        self.folder = pathlib.Path(tempfile.mkdtemp(prefix="holdout-", dir=HERE / "tmp"))
        self.addCleanup(shutil.rmtree, self.folder)
        self.empty = self.folder / "empty"
        self.empty.mkdir()
        self.home = Home(str(self.folder / "home"))

    def start(self, command, **env):
        # A made-up home and a fixed time zone, so that no real session can be read by mistake.
        env = {"PATH": os.environ["PATH"], "HOME": str(self.empty), "TZ": "Europe/Berlin", "LANG": "en_US.UTF-8", **env}
        try:
            return subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=300)
        except FileNotFoundError:
            self.fail("%s is not installed" % command[0])

    def raw(self, *args, sandbox=False):
        """The program with these arguments and no others."""
        command = [sys.executable, "-B", "-m", "friction", *args]
        done = self.start(["sandbox-exec", "-p", SANDBOX, *command] if sandbox else command, PYTHONPATH=str(ROOT / "src"))
        if "No module named friction" in done.stderr:
            self.fail("the program is missing: no friction package in %s/src" % ROOT)
        return done

    def friction(self, *args, exit=0, sandbox=False, period=NOVEMBER):
        done = self.raw(*args, "--home", self.home.folder, *period, sandbox=sandbox)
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
