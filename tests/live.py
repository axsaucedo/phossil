"""Compare with ccusage and jq on closed days of the real sessions. Prints names of comparisons and equal or not, never a value."""
import datetime
import json
import pathlib
import subprocess
import sys
import time

from helper import ccusage, start, tokens, total

HOME = pathlib.Path.home()
DAYS = 14
today = datetime.date.today()
since, until = today - datetime.timedelta(days=DAYS), today - datetime.timedelta(days=1)
PERIOD = ("--since", str(since), "--until", str(until))
# One line for each call and each result, from every readable record of the files changed since the first day.
# Records of the type api-request-blob repeat calls of the past without a time. They are no part of the conversation.
RAW = """fromjson? | select(type == "object" and (.type == "user" or .type == "assistant")) | . as $r | .message | objects | .content | arrays | .[] | objects
| if .type == "tool_use" then ["call", .id, $r.timestamp]
  elif .type == "tool_result" then ["result", .tool_use_id, .is_error == true, $r.toolDenialKind] else empty end"""
unequal = 0


def compare(name, ours, theirs):
    global unequal
    unequal += ours != theirs
    print(f"{'equal    ' if ours == theirs else 'NOT EQUAL'}  {name}", flush=True)


def raw():
    """Calls that start in the period, and the flags of their results. Without copies: an id counts once."""
    first = datetime.datetime.combine(since, datetime.time()).strftime("%Y-%m-%d %H:%M:%S")
    find = subprocess.Popen(["/usr/bin/find", str(HOME / ".claude/projects"), "-name", "*.jsonl", "-newermt", first, "-print0"], stdout=subprocess.PIPE)
    out = subprocess.run(["xargs", "-0", "jq", "-R", "-c", RAW], stdin=find.stdout, capture_output=True, text=True, check=True).stdout
    find.wait()
    called, flagged, denied = {}, set(), {}
    for line in out.splitlines():
        kind, name, *rest = json.loads(line)
        if kind == "call":
            called.setdefault(name, rest[0])
        else:
            flagged |= {name} if rest[0] else set()
            denied.setdefault(name, rest[1])
    inside = {name for name, at in called.items() if since <= datetime.datetime.fromisoformat(at).astimezone().date() <= until}
    stops = {name for name in inside if denied.get(name) in ("interrupted", "cancelled")}
    return len(inside), len(inside & flagged), sum(bool(denied.get(name)) for name in inside) - len(stops), len(stops)


begin = time.monotonic()
done = start(HOME, "calls", "--json", "--days", str(DAYS), tz=None, inside=True)
seconds = time.monotonic() - begin
if done.returncode:
    sys.exit("friction failed")

ours, theirs = tokens(HOME, *PERIOD, tz=None), ccusage(HOME, "--since", f"{since:%Y%m%d}", "--until", f"{until:%Y%m%d}", tz=None)
for back in range(DAYS, 0, -1):
    day = str(today - datetime.timedelta(days=back))
    if day in ours or day in theirs:
        compare(f"tokens, {back} days ago, ccusage", ours.get(day), theirs.get(day))

table = json.loads(start(HOME, "calls", "--json", *PERIOD, tz=None).stdout)["rows"]
calls, flags, refused, stopped = raw()
compare("calls, jq", total(table, "calls"), calls)
compare("error flags, jq", total(table, "failed", "refused", "stopped", "not_run"), flags)
compare("refused, jq", total(table, "refused"), refused)
compare("stopped, jq", total(table, "stopped"), stopped)
print(f"two weeks take {seconds:.0f} seconds")
sys.exit(bool(unequal))
