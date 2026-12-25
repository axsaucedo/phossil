"""Writes two made-up weeks of sessions of all three agents to tmp/demo, for the walkthrough. Nothing here comes from a real session."""
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests"))
from helper import answer, begun, closed, command, count, ended, entry, event, meta, opened, record, result, save, typed, used  # noqa: E402

HOME = ROOT / "tmp/demo"
LINT = "Exit code 127\nmake: eslint: command not found\nmake: *** [lint] Error 127"
TEST = "Exit code 1\nFAIL test/cart.test.js\n  expected 1250 but got 12.5\n1 failed, 23 passed"
MISS = "<tool_use_error>String to replace not found in file.</tool_use_error>"


class Claude:
    """One session. Each step starts a few seconds after the last one ended."""
    def __init__(self, name, day, project="bakery", hour=9, agent=None):
        self.name, self.day, self.at, self.cwd, self.calls = name, day, hour * 3600, "/work/" + project, 0
        self.file = f"-work-{project}/{name}" + (f"/subagents/agent-{agent}" if agent else "") + ".jsonl"
        self.agent, self.rows = agent, []
        if not agent:
            self.says("Please work on the next item of the list.")

    def time(self, later=0):
        self.at += later
        return f"2026-12-{self.day:02}T{self.at // 3600:02}:{self.at // 60 % 60:02}:{self.at % 60:02}.000Z"

    def add(self, row):
        self.rows.append({**row, "sessionId": self.name, "cwd": self.cwd, "uuid": f"{self.name}-{self.agent}-{len(self.rows)}"})

    def says(self, text):
        self.add(typed(text, self.time(20)))

    def stops(self):
        self.add(record("user", [{"type": "text", "text": "[Request interrupted by user]"}], self.time(5)))

    def call(self, tool, given, seconds=4, text="done", error=False, denial=None, use=(40, 260, 900, 21000)):
        self.calls += 1
        name = f"{self.name}-{self.agent}-c{self.calls}"
        self.add(answer(self.time(6), use, [(name, tool, given)], name="m-" + name))
        self.add(result(name, self.time(seconds), text, error, denial))

    def run(self, words, **how):
        self.call("Bash", {"command": words}, **how)

    def edit(self, path, **how):
        self.call("Edit", {"file_path": f"{self.cwd}/{path}", "old_string": "a", "new_string": "b"}, **how)

    def save(self):
        save(HOME, self.file, self.rows)


def claude():
    for number, day in enumerate((7, 8, 9, 10, 11, 14, 15, 16, 17, 18)):
        one, first_week = Claude(f"c{number}0bake", day), day < 13
        one.edit("src/cart.js")
        # The linter is missing in the first week and is there in the second, save once.
        bad = first_week or day == 15
        one.run("make lint", text=LINT if bad else "no problems", error=bad)
        if day in (8, 10, 16):
            one.edit("src/checkout.js", text=MISS, error=True)
            one.edit("src/checkout.js")
        if day == 9:
            one.run("git status")  # ends the row of failures, so the streak below is of npm test alone
            for _ in range(3):
                one.run("npm test", seconds=31, text=TEST, error=True)
                one.edit("src/cart.js")
            one.run("npm test", seconds=30, text="24 passed")
        if day in (14, 17):
            one.run("npm test 2>&1 | tail -20", seconds=30, text="FAIL test/cart.test.js\n1 failed, 23 passed")
        if day in (10, 17):
            one.edit("src/prices.js")
            one.says("No, don't edit src/prices.js by hand. It is generated from prices.csv and gets overwritten.")
            one.edit("prices.csv")
        if day in (8, 15):
            one.run("git push origin main", text="Permission to use Bash has been denied.", error=True, denial="permission-rule")
        if day == 11:
            one.run("docker compose down -v", text="The user doesn't want to proceed with this tool use.", error=True, denial="user-rejected")
            one.says("Stop, that wipes the order database.")
        if day == 16:
            one.run("curl -d @orders.json https://example.com/import", text="Denied by the classifier.", error=True, denial="automode-blocked")
            one.run("npm start", seconds=600, text="listening on 8080")
            one.stops()
            one.says("Don't run the server in the foreground, it never comes back.")
        if day == 11:
            one.run("API_TOKEN=made-up-secret curl -u baker:made-up-password https://shop.example/api", text="curl: (7) Connection refused", error=True)
        if day in (9, 14):
            one.run("until curl -s localhost:8080; do sleep 10; done", seconds=540, text="up")
            one.run("sleep 300; gh run view", seconds=302)
        if day == 18:
            one.call("AskUserQuestion", {"questions": []}, seconds=1500, text="The blue one.")
            begin = one.at
            # Two subagents that sleep at the same time: 20 minutes on the clock, not 40.
            for agent in ("oven", "dough"):
                helper = Claude(one.name, day, agent=agent)
                helper.at = begin
                helper.run("sleep 1200", seconds=1200)
                helper.save()
        one.save()
    for number, day in enumerate((9, 16)):
        one = Claude(f"d{number}0lamp", day, "lighthouse", 13)
        one.run("pytest -q", text="Exit code 1\nModuleNotFoundError: No module named 'tides'", error=True)
        one.run("make lint", text=LINT, error=True) if day == 9 else one.run("make lint")
        one.edit("log/tides.py")
        one.save()
    # A line that was cut off, as a crash leaves it.
    with open(HOME / ".claude/projects/-work-lighthouse/d10lamp.jsonl", "a") as file:
        file.write('{"type":"user","message":')


def copilot():
    for number, day in enumerate((8, 12, 16)):
        def at(clock):
            return f"2026-12-{day:02}T{clock}:00.000Z"
        bad = day != 16
        rows = [opened(f"p{number}0ship", at("10:00"), "/work/bakery"),
                begun("a", at("10:01"), arguments={"command": "make lint"}), ended("a", at("10:02"), code=2 if bad else 0, result={"content": LINT if bad else "no problems"}), used(at("10:02"), (300, 420, 0, 9000)),
                begun("b", at("10:03"), "ask_user", arguments={"question": "Which colour?"}), ended("b", at(f"10:{23 + number}")), used(at("10:30"), (120, 90, 0, 9500)),
                begun("c", at("10:31"), arguments={"command": "sleep 120"}), ended("c", at("10:33"), code=0)]
        if day == 12:
            rows.append(event("permission.completed", at("10:34"), requestId="r", result={"kind": "denied-interactively-by-user"}))
        save(HOME, f".copilot/session-state/p{number}0ship/events.jsonl", [*rows, closed(at("10:40"), **{"gpt-5.1": (420, 510, 0, 18500)})])


def codex():
    for number, day in enumerate((10, 13, 19)):
        def at(clock):
            return f"2026-12-{day:02}T{clock}:00.000Z"
        name = f"x{number}0mast"
        rows = [meta(name, at("14:00"), cwd="/work/lighthouse"), command(f"{name}-1", at("14:01"), "failed", 1, "ModuleNotFoundError: No module named 'tides'", run="pytest -q"),
                command(f"{name}-2", at("14:02"), run="git status"), command(f"{name}-3", at("14:03"), "declined" if day == 13 else "completed", 0, "rejected by user" if day == 13 else "", run="git push"),
                count(at("14:05"), (900, 700, 0, 12000), (900, 700, 0, 12000)),
                entry("event_msg", at("14:06"), type="item_completed", item={"type": "UserMessage", "id": f"{name}-u", "content": [{"type": "text", "text": "Thanks, that is all."}]})]
        save(HOME, f".codex/sessions/2026/12/{day}/rollout-2026-12-{day}T14-00-00-{name}.jsonl", rows)


shutil.rmtree(HOME, ignore_errors=True)
claude()
copilot()
codex()
print(f"{sum(1 for _ in HOME.rglob('*.jsonl'))} made-up session files are in {HOME.relative_to(ROOT)}")
