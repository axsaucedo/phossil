"""Compare with ccusage and jq on closed days of the real sessions. Prints names of comparisons and equal or not, never a value."""
import datetime
import json
import pathlib
import subprocess
import sys
import time

import live_groups
import live_report
from helper import ccusage, home, start, tokens, total

HOME = pathlib.Path.home()
DAYS = 14
today = datetime.date.today()
since, until = today - datetime.timedelta(days=DAYS), today - datetime.timedelta(days=1)
PERIOD = ("--since", str(since), "--until", str(until))
# One line for each call and each result, from every readable record of the files changed since the first day.
# Records of the type api-request-blob repeat calls of the past without a time. They are no part of the conversation.
RAW = """fromjson? | select(type == "object" and (.type == "user" or .type == "assistant")) | . as $r | .message | objects | .content | arrays | .[] | objects
| if .type == "tool_use" then ["call", .id, $r.timestamp]
  elif .type == "tool_result" then ["result", .tool_use_id, .is_error == true, $r.toolDenialKind
    // (if .is_error == true and (.content | if type == "array" then .[0].text // "" else . // "" end | test("^\\\\s*The user doesn't want to (proceed|take this action)")) then "in words" else null end)] else empty end"""
# The same for the other two, with the id of the record or of the item: that is what copies share.
COPILOT = """fromjson? | objects | if .type == "tool.execution_start" then ["call", .id, .data.toolCallId, .timestamp]
elif .type == "tool.execution_complete" then ["end", .id, .data.toolCallId, .data.success == false, (.data.shellExecution.exitCode // 0) != 0]
elif .type == "permission.completed" then ["answer", .id, .data.result.kind, .timestamp] else empty end"""
CODEX = """fromjson? | objects | .timestamp as $at | .payload | objects
| if .type == "function_call" or .type == "custom_tool_call" then ["call", .call_id, $at, .name]
  elif .type == "custom_tool_call_output" then ["output", .call_id, (.output | if type == "array" then .[0].text else . end | startswith("Script failed"))]
  elif .type == "item_completed" and .item.type == "CommandExecution" then ["command", .item.id, .started_at_ms, .item.status, .item.exit_code] else empty end"""
CLOSINGS = """fromjson? | objects | [input_filename, .id, .type]"""
unequal = 0


def compare(name, ours, theirs):
    global unequal
    unequal += ours != theirs
    print(f"{'equal    ' if ours == theirs else 'NOT EQUAL'}  {name}", flush=True)


def changed(folder, name="*.jsonl"):
    """Files changed since the first day, as find sees them."""
    if not (HOME / folder).exists():
        return ""
    first = datetime.datetime.combine(since, datetime.time()).strftime("%Y-%m-%d %H:%M:%S")
    return subprocess.run(["/usr/bin/find", str(HOME / folder), "-name", name, "-newermt", first, "-print0"], capture_output=True, text=True, check=True).stdout


def lines(program, files):
    out = subprocess.run(["xargs", "-0", "jq", "-R", "-c", program], input=files, capture_output=True, text=True, check=True).stdout
    return map(json.loads, out.splitlines())


def inside(at):
    at = datetime.datetime.fromtimestamp(at / 1000) if isinstance(at, int) else datetime.datetime.fromisoformat(at).astimezone()
    return since <= at.date() <= until


def raw():
    """Calls that start in the period, and the flags of their results. Without copies: an id counts once."""
    called, flagged, denied = {}, set(), {}
    for kind, name, *rest in lines(RAW, changed(".claude/projects")):
        if kind == "call":
            called.setdefault(name, rest[0])
        else:
            flagged |= {name} if rest[0] else set()
            denied.setdefault(name, rest[1])
    mine = {name for name, at in called.items() if inside(at)}
    stops = {name for name in mine if denied.get(name) in ("interrupted", "cancelled")}
    return len(mine), len(mine & flagged), sum(bool(denied.get(name)) for name in mine) - len(stops), len(stops)


def raw_copilot():
    """Calls, failed calls, calls without an end, and refusals."""
    seen, called, ended, refused = set(), {}, {}, 0
    for kind, record, what, *rest in lines(COPILOT, changed(".copilot/session-state", "events.jsonl")):
        if record in seen:
            continue
        seen.add(record)
        if kind == "call":
            called.setdefault(what, rest[0])
        elif kind == "end":
            ended.setdefault(what, any(rest))
        else:
            refused += what.startswith("denied") and inside(rest[0])
    mine = {name for name, at in called.items() if inside(at)}
    return len(mine), sum(ended.get(name, False) for name in mine), len(mine - set(ended)), refused


def raw_codex():
    """Calls of the model, scripts that failed, commands, commands by status, and commands by exit code."""
    called, failed, commands = {}, set(), {}
    for kind, name, *rest in lines(CODEX, changed(".codex/sessions") + changed(".codex/archived_sessions")):
        if kind == "call":
            called[name] = min(called.get(name, rest), rest)
        elif kind == "output":
            failed |= {name} if rest[0] else set()
        else:
            commands.setdefault(name, rest)
    mine = {name for name, (at, tool) in called.items() if inside(at)}
    done = [rest for rest in commands.values() if inside(rest[0])]
    return len(mine), sum(called[name][1] == "exec" for name in mine & failed), len(done), sum(status == "failed" for _, status, _ in done), sum(code != 0 for *_, code in done)


def link(folder, name):
    """Only this part of the real home, as a link below a made-up one. ccusage follows a link to a file, but none to the folder of a session."""
    (folder / name).parent.mkdir(parents=True, exist_ok=True)
    (folder / name).symlink_to(HOME / name)


def closed_sessions():
    """Copilot sessions with nothing after their last closing, in lists where no two hold copies of each other: ccusage counts copies twice."""
    records, last = {}, {}
    for file, record, kind in lines(CLOSINGS, changed(".copilot/session-state", "events.jsonl")):
        records.setdefault(file, set()).add(record)
        if kind in ("session.shutdown", "session.usage_record", "assistant.message"):
            last[file] = kind
    groups = []
    for file, ids in records.items():
        if last.get(file) == "session.shutdown":
            group = next((group for group in groups if not any(ids & records[other] for other in group)), None)
            groups.append([file]) if group is None else group.append(file)
    return [[pathlib.Path(file).relative_to(HOME) for file in group] for group in groups]


live_report.check(compare, since, until)
live_groups.check(compare, lines, changed, inside, PERIOD)

begin = time.monotonic()
done = start(HOME, "calls", "--json", "--days", str(DAYS), tz=None, inside=True)
seconds = time.monotonic() - begin
if done.returncode:
    sys.exit("friction failed")

with home() as folder:
    link(folder, ".codex/sessions")
    link(folder, ".codex/archived_sessions")
    for agent, place in (("claude", HOME), ("codex", folder)):
        ours = tokens(HOME, *PERIOD, "--agent", agent, tz=None)
        theirs = ccusage(place, "--since", f"{since:%Y%m%d}", "--until", f"{until:%Y%m%d}", tz=None, agent=agent)
        for back in range(DAYS, 0, -1):
            day = str(today - datetime.timedelta(days=back))
            if day in ours or day in theirs:
                compare(f"{agent}: tokens, {back} days ago, ccusage", ours.get(day), theirs.get(day))

for number, group in enumerate(closed_sessions(), 1):
    with home() as folder:
        for name in group:
            link(folder, name)
        ours, theirs = tokens(folder, "--since", "2020-01-01", tz=None), ccusage(folder, tz=None, agent="copilot")
        compare(f"copilot: tokens of closed sessions, list {number}, ccusage", *(list(map(sum, zip(*days.values()))) for days in (ours, theirs)))

every = json.loads(start(HOME, "calls", "--json", *PERIOD, tz=None).stdout)["rows"]
table = [row for row in every if row["agent"] == "claude"]
calls, flags, refused, stopped = raw()
compare("claude: calls, jq", total(table, "calls"), calls)
compare("claude: error flags, jq", total(table, "failed", "refused", "stopped", "not_run"), flags)
compare("claude: refused, jq", total(table, "refused"), refused)
compare("claude: stopped, jq", total(table, "stopped"), stopped)

table = [row for row in every if row["agent"] == "copilot"]
calls, failed, open_, refused = raw_copilot()
compare("copilot: calls, jq", total(table, "calls"), calls)
compare("copilot: success false or an exit code, jq", total(table, "failed"), failed)
compare("copilot: calls without an end, jq", total(table, "unmarked"), open_)
said = json.loads(start(HOME, "refusals", "--json", *PERIOD, "--agent", "copilot", tz=None).stdout)["rows"]
compare("copilot: refusals, jq", total(said, "count"), refused)

commands = [row for row in every if row["agent"] == "codex" and row["tool"] == "command"]
table = [row for row in every if row["agent"] == "codex" and row["tool"] != "command"]
calls, scripts, ran, by_status, by_code = raw_codex()
compare("codex: calls of the model, jq", total(table, "calls"), calls)
compare("codex: scripts that failed, jq", total(table, "failed"), scripts)
compare("codex: commands, jq", total(commands, "calls"), ran)
compare("codex: failed status, jq", total(commands, "failed"), by_status)
compare("codex: exit code not 0, jq", total(commands, "failed", "refused"), by_code)
print(f"two weeks of all three take {seconds:.0f} seconds")
sys.exit(bool(unequal))
