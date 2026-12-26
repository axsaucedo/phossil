"""demo.py : writes made-up sessions of three agents, and the small project that some of them are about, to tmp/guide.
demo.py more : lets the newest of them go on, as if its agent worked right now. Nothing here comes from a real session.
The dates count back from today, so that filters such as d:7 always find something."""
import datetime as dt, json, pathlib, random, shutil, sys, uuid
ROOT = pathlib.Path(__file__).resolve().parents[2] / "tmp/guide"; HOME = ROOT / "home"; NOW = dt.datetime.now(dt.timezone.utc).replace(microsecond=0); R = random.Random(7)
newid = lambda: str(uuid.UUID(int=R.getrandbits(128), version=4)); iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%S.000Z")
LINT = "make: eslint: command not found\nmake: *** [lint] Error 127"; CART = "FAIL test/cart.test.js\n  a dozen rolls: expected 1250 but got 12.5\n1 failed, 23 passed"; TIDES = "ModuleNotFoundError: No module named 'tides'"

# What happens in a session: ("you", text), ("says", text), ("run", command, seconds, output, exit code), ("edit", file, old, new), ("write", file, text),
# ("look", how many files), ("asks", question, seconds, answer), ("forbidden", command), ("refused", command), ("helper", task, seconds).
run = lambda command, output="", code=0, seconds=4: ("run", command, seconds, output, code)
STORY = [  # agent, project, days ago, hour, steps
    ("claude", "bakery", 0, 0, [("you", "the invoice PDF is cut off after the second page"), ("look", 6), run("node scripts/invoice.js 1042", "wrote out/1042.pdf, 2 pages"), ("says", "The page height is fixed at two pages. I will let it grow with the order."), ("edit", "src/invoice.js", "pages = 2", "pages = Math.ceil(lines / 40)"), run("npm test", "24 passed", 0, 31)]),
    ("codex", "lighthouse", 1, 16, [("you", "add the winter tides to the log and check them against the almanac"), ("look", 5), run("pytest -q", TIDES, 1), run("PYTHONPATH=log pytest -q", "18 passed", 0, 9), ("says", "The winter tides are in and agree with the almanac to the minute. The tests need PYTHONPATH=log, which the README does not say.")]),
    ("claude", "bakery", 1, 10, [("you", "raise the price of the sourdough to 5.40"), ("edit", "src/prices.js", "sourdough: 520", "sourdough: 540"), ("you", "No, don't edit src/prices.js by hand. It is made from prices.csv and gets overwritten."), ("edit", "prices.csv", "sourdough,520", "sourdough,540"), run("make prices", "wrote src/prices.js"), run("make lint", LINT, 2), ("says", "Done. The linter is not installed here, so I could not run it.")]),
    ("copilot", "orchard", 2, 14, [("you", "why does the watering plan skip the pear trees?"), ("look", 7), run("grep -rn pear plans/", "plans/north.yaml:14: - paer"), ("says", "The plan says paer in line 14, so no tree matches."), run("make plan", "planned 212 trees, 0 skipped")]),
    ("claude", "bakery", 3, 11, [("you", "customers see the wrong date on orders placed after midnight, find out why"), ("helper", "look for every place that formats a date", 90), ("helper", "read how the shop handles time zones", 90), ("says", "Both reports agree: the order page formats the date in UTC, the mail in local time."), ("edit", "src/dates.js", "toISOString()", "toLocaleDateString('en-GB', { timeZone: shop.zone })"), run("npm test", CART, 1, 33), ("look", 4), run("npm test", "24 passed", 0, 30), ("forbidden", "git push origin main"), ("says", "Fixed and tested. I am not allowed to push, so that is yours.")]),
    ("codex", "bakery", 4, 9, [("you", "make the search on the shop page faster"), ("look", 12), run("npm run bench", "search: 840 ms for 1,200 items", 0, 48), run("npm run bench", "search: 31 ms for 1,200 items", 0, 47), run("make lint", LINT, 2), ("says", "Search takes 31 ms instead of 840. The index is built once and not for every letter.")]),
    ("claude", "orchard", 5, 15, [("you", "plan the frost alarm: which sensors, which limit, who gets the message"), ("look", 9), ("asks", "At which temperature should the alarm go off?", 1500, "At 1 degree, blossoms die at minus 2."), ("write", "plans/frost.md", "# Frost alarm\n\nAt 1 degree the nearest two people get a message. Sensors: north, well, gate."), ("says", "The plan is in plans/frost.md.")]),
    ("claude", "bakery", 6, 10, [("you", "the shop does not start on my laptop"), run("npm start", "listening on 8080", 0, 600), ("you", "don't run the server in the foreground, it never comes back"), run("(npm start &) && until curl -s localhost:8080; do sleep 2; done", "ok", 0, 6), ("says", "It starts now. The port was taken by the old version."), run("make lint", LINT, 2)]),
    ("copilot", "lighthouse", 6, 17, [("you", "the fog horn page loads twice"), ("look", 5), ("edit", "log/horn.py", "refresh()\nrefresh()", "refresh()"), run("pytest -q", TIDES, 1), ("says", "One call too many. I could not run the tests: the module tides is not found.")]),
    ("claude", "lighthouse", 8, 13, [("you", "write the monthly report of the lamp hours"), ("look", 6), run("python3 log/report.py --month 11", "lamp: 412 h, 2 bulbs changed"), ("write", "reports/november.md", "The lamp burned 412 hours and two bulbs were changed."), ("says", "The report is in reports/november.md.")]),
    ("claude", "bakery", 9, 9, [("you", "a dozen rolls costs 12.5 cents in the cart, that is wrong"), ("look", 5), run("npm test", CART, 1, 31), ("edit", "src/cart.js", "price * 12 / 100", "price * 12"), run("npm test", CART, 1, 31), ("edit", "src/cart.js", "total / 100", "total"), run("npm test", "24 passed", 0, 30), ("says", "The price was divided by 100 in two places."), run("make lint", LINT, 2)]),
    ("codex", "orchard", 10, 11, [("you", "sort the harvest list by tree and not by day"), ("look", 4), run("make harvest", "wrote harvest.csv, 1,904 rows"), ("says", "harvest.csv is sorted by tree, then by day.")]),
    ("claude", "bakery", 11, 16, [("you", "clean up the test database"), run("docker compose ps", "orders-db   running"), ("refused", "docker compose down -v"), ("you", "Stop, that wipes the orders. Only delete the rows of the test customer."), run("node scripts/forget.js test@example.com", "deleted 41 rows"), ("says", "41 rows of the test customer are gone, nothing else.")]),
    ("claude", "bakery", 12, 10, [("you", "add a price for the rye bread"), ("edit", "src/prices.js", "};", "  rye: 480,\n};"), run("make prices", "wrote src/prices.js"), ("look", 3), ("says", "The rye bread vanished again: make prices writes src/prices.js anew from prices.csv."), ("edit", "prices.csv", "sourdough,520", "sourdough,520\nrye,480"), run("make prices", "wrote src/prices.js"), ("forbidden", "git push origin main")]),
    ("codex", "lighthouse", 13, 14, [("you", "read the old log books into one table"), ("look", 14), run("python3 log/books.py", "read 31 books, 11,240 entries", 0, 95), ("says", "All 31 books are in one table with 11,240 entries.")]),
    ("copilot", "bakery", 13, 11, [("you", "put the opening hours into the footer"), ("edit", "src/footer.js", "", "Open 7 to 18, closed on Monday"), run("make lint", LINT, 2), ("says", "The hours are in the footer. make lint fails since eslint is not found.")]),
]
PROJECT = {
    "Makefile": "lint:\n\teslint src\n\nprices:\n\tsh scripts/prices.sh\n\ntest:\n\tnpm test\n",
    "package.json": json.dumps({"name": "bakery", "private": True, "scripts": {"start": "node src/server.js", "test": "node --test test"}, "devDependencies": {}}, indent=2) + "\n",
    "README.md": "# Bakery\n\nThe shop of a small bakery. `npm start` runs it on port 8080, `make lint` checks the code, `npm test` runs the tests.\n\nThis is the made-up project of a guide. Only the files that its story needs are here, so there are no tests and no invoices.\n",
    "CLAUDE.md": "Run `make lint` and `npm test` before you say that something is done.\n",
    "prices.csv": "roll,95\nsourdough,540\nrye,480\n",
    "scripts/prices.sh": "#!/bin/sh\n# Writes src/prices.js from prices.csv.\n{ echo 'module.exports = {'; sed 's/\\(.*\\),\\(.*\\)/  \\1: \\2,/' prices.csv; echo '};'; } > src/prices.js\n",
    "src/prices.js": "module.exports = {\n  roll: 95,\n  sourdough: 540,\n  rye: 480,\n};\n",
    "src/cart.js": "const prices = require('./prices');\nexports.dozen = (name) => prices[name] * 12;\n",
    "src/server.js": "require('http').createServer((_, answer) => answer.end('ok')).listen(8080, () => console.log('listening on 8080'));\n",
}
FILES = "cart orders dates search footer invoice mail stock map log plan report sensor page table".split()

def calls(steps, at, cwd):
    """The steps with their times: (kind, began, ended, tool, input, output, how it ended) or (kind, at, text)."""
    for step in steps:
        kind, at = step[0], at + dt.timedelta(seconds=R.randint(5, 25)); soon = lambda n: at + dt.timedelta(seconds=n)
        if kind in ("you", "says"): yield kind, at, step[1]
        elif kind == "run": yield "call", at, (at := soon(step[2])), "Bash", {"command": step[1]}, step[3], "failed" if step[4] else "ok"
        elif kind == "edit": yield "call", at, soon(1), "Edit", {"file_path": f"{cwd}/{step[1]}", "old_string": step[2], "new_string": step[3]}, f"{step[1]} is changed", "ok"
        elif kind == "write": yield "call", at, soon(1), "Write", {"file_path": f"{cwd}/{step[1]}", "content": step[2]}, f"{step[1]} is written", "ok"
        elif kind == "asks": yield "call", at, (at := soon(step[2])), "AskUserQuestion", {"question": step[1]}, step[3], "ok"
        elif kind == "helper": yield "call", at, (at := soon(step[2])), "Agent", {"description": step[1], "prompt": step[1]}, "All places are in my report.", "ok"
        elif kind == "forbidden": yield "call", at, at, "Bash", {"command": step[1]}, "Permission to use Bash with this command has been denied.", "rule"
        elif kind == "refused": yield "call", at, soon(9), "Bash", {"command": step[1]}, "The user doesn't want to proceed with this tool use.", "you"
        elif kind == "look":
            for _ in range(step[1]):
                name = R.choice(FILES); at += dt.timedelta(seconds=R.randint(2, 9))
                if R.random() < 0.3: yield "call", at, at, "Grep", {"pattern": name, "path": "src"}, f"src/{name}.js:12\nsrc/{R.choice(FILES)}.js:40", "ok"
                else: yield "call", at, at, "Read", {"file_path": f"{cwd}/src/{name}.js"}, "\n".join(f"{n:4}  // line {n} of {name}" for n in range(1, R.randint(8, 60))), "ok"

def save(path, rows, more="w"):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, more) as file: file.writelines(json.dumps(row, separators=(",", ":")) + "\n" for row in rows)

def claude(sid, cwd, steps, start, agent=None):
    base = {"sessionId": sid, "cwd": cwd, "gitBranch": "main", "version": "2.1.0", "isSidechain": bool(agent), **({"agentId": agent} if agent else {"entrypoint": "cli"})}
    use = lambda: {"input_tokens": R.randint(3, 40), "output_tokens": R.randint(60, 900), "cache_creation_input_tokens": R.randint(400, 5000), "cache_read_input_tokens": R.randint(15000, 90000)}
    said = lambda at, block: {**base, "type": "assistant", "uuid": newid(), "timestamp": iso(at), "message": {"role": "assistant", "id": "msg_" + newid()[:12], "model": "claude-sonnet-5-6" if agent else "claude-opus-5-6", "content": [block], "usage": use()}}
    heard = lambda at, content, **more: {**base, "type": "user", "uuid": newid(), "timestamp": iso(at), "message": {"role": "user", "content": content}, **more}
    for step in calls(steps, start, cwd):
        if step[0] == "you": yield heard(step[1], step[2], origin={"kind": "human"})
        elif step[0] == "says": yield said(step[1], {"type": "text", "text": step[2]})
        else:
            _, began, ended, tool, given, output, how = step; call = "toolu_" + newid()[:12]
            yield said(began, {"type": "tool_use", "id": call, "name": tool, "input": given})
            yield heard(ended, [{"type": "tool_result", "tool_use_id": call, "content": ("Exit code 1\n" if how == "failed" else "") + output, "is_error": how != "ok"}], **({"toolDenialKind": {"rule": "permission-rule", "you": "user-rejected"}[how]} if how in ("rule", "you") else {}))

def codex(sid, cwd, steps, start):
    row = lambda at, kind, **payload: {"timestamp": iso(at), "type": kind, "payload": payload}; total = [0, 0, 0]
    yield row(start, "session_meta", id=sid, cwd=cwd, cli_version="0.99.0", source="cli"); yield row(start, "turn_context", cwd=cwd, model="gpt-6.2-astra")
    for step in calls(steps, start, cwd):
        if step[0] != "call": yield row(step[1], "event_msg", type="user_message" if step[0] == "you" else "agent_message", message=step[2]); continue
        _, began, ended, tool, given, output, how = step; call = "call_" + newid()[:12]; command = given.get("command") or f"sed -n 1,200p {given.get('file_path') or given.get('path')}"
        yield row(began, "response_item", type="function_call", call_id=call, name="exec_command", arguments=json.dumps({"cmd": command, "workdir": cwd}))
        yield row(ended, "response_item", type="function_call_output", call_id=call, output=f"Wall time: {(ended - began).seconds} seconds\nProcess exited with code {int(how != 'ok')}\nOutput:\n{output}")
        last = [R.randint(12000, 16000), R.randint(9000, 11000), R.randint(60, 700)]; total = [a + b for a, b in zip(total, last)]; name = ("input_tokens", "cached_input_tokens", "output_tokens")
        yield row(ended, "event_msg", type="token_count", info={"total_token_usage": dict(zip(name, total)), "last_token_usage": dict(zip(name, last))})

def copilot(sid, cwd, steps, start):
    row = lambda at, kind, **data: {"type": kind, "id": newid(), "timestamp": iso(at), "data": data}; yield row(start, "session.start", sessionId=sid, version=1, context={"cwd": cwd})
    for step in calls(steps, start, cwd):
        if step[0] != "call": yield row(step[1], "user.message" if step[0] == "you" else "assistant.message", content=step[2]); continue
        _, began, ended, tool, given, output, how = step; call = "call_" + newid()[:12]
        yield row(began, "tool.execution_start", toolCallId=call, toolName={"Bash": "bash", "Read": "view", "Grep": "grep"}.get(tool, "edit"), arguments=given); yield row(ended, "tool.execution_complete", toolCallId=call, success=how == "ok", shellExecution={"exitCode": int(how != "ok")}, result={"content": output})
        yield row(ended, "session.usage_record", usage={"model": "gpt-6-luna", "inputTokens": 21000, "outputTokens": R.randint(60, 600), "cacheWriteTokens": 300, "cacheReadTokens": 18000})

def main():
    shutil.rmtree(ROOT, ignore_errors=True)
    for name, text in PROJECT.items(): (ROOT / "bakery" / name).parent.mkdir(parents=True, exist_ok=True); (ROOT / "bakery" / name).write_text(text)
    for agent, project, ago, hour, steps in STORY:
        sid, cwd = newid(), str(ROOT / project); start = NOW - dt.timedelta(minutes=6) if ago == 0 else (NOW - dt.timedelta(days=ago)).replace(hour=hour - 1, minute=R.randint(0, 50))
        if agent == "claude":
            folder = HOME / ".claude/projects" / cwd.replace("/", "-"); save(folder / f"{sid}.jsonl", claude(sid, cwd, steps, start))
            for step in steps:
                if step[0] == "helper":
                    start += dt.timedelta(seconds=20)
                    one = "a" + newid()[:12]; save(folder / sid / "subagents" / f"agent-{one}.jsonl", claude(sid, cwd, [("you", step[1]), ("look", 11), ("says", "All places are in my report.")], start, one)); (folder / sid / "subagents" / f"agent-{one}.meta.json").write_text(json.dumps({"description": step[1]}))
        elif agent == "codex": save(HOME / f".codex/sessions/{start:%Y/%m/%d}/rollout-{start:%Y-%m-%dT%H-%M-%S}-{sid}.jsonl", codex(sid, cwd, steps, start))
        else: save(HOME / f".copilot/session-state/{sid}/events.jsonl", copilot(sid, cwd, steps, start))
    print(f"{len(STORY)} made-up sessions, 2 helpers and the project bakery are in {ROOT}")

def more():
    path = max(HOME.glob(".claude/projects/*/*.jsonl"), key=lambda p: json.loads(p.read_text().splitlines()[-1])["timestamp"]); first = json.loads(path.read_text().splitlines()[0]); R.seed()
    save(path, claude(first["sessionId"], first["cwd"], [run("node scripts/invoice.js 1042", "wrote out/1042.pdf, 5 pages"), ("says", "The invoice has all five pages now.")], NOW - dt.timedelta(seconds=60)), "a"); print("the newest session went on")

if __name__ == "__main__":
    if sys.argv[1:] != ["more"]: main()
    elif HOME.exists(): more()
    else: sys.exit("there are no made-up sessions yet: make try-demo")
