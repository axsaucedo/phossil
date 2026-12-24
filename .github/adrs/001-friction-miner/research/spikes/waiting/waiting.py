"""How waiting shows up, and hours without counting a minute twice. Prints totals and fixed names only."""
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "claude-format"))
from common import blocks, files, records, show, text_of, tool_name, version_of  # noqa: E402

WAIT_TOOLS = {"Poll", "TaskOutput", "BashOutput", "Monitor", "ScheduleWakeup"}
SLEEP = re.compile(r"(?:^|[;&|(\n]|\bdo|\bthen)\s*sleep\s+[\d.$]")
LOOP = re.compile(r"\b(while|until|for)\b[\s\S]*\bsleep\b[\s\S]*\bdone\b")
WAITER = re.compile(r"\bph wait\b|\bgh (run|pr checks)\b.*\bwatch\b|--watch\b|\b(kubectl|docker) .{0,40}\bwait\b|\btail -f\b")
NOTICE = re.compile(r"<tool-use-id>([^<]+)</tool-use-id>[\s\S]*?<status>(completed|failed|killed|stopped)</status>")


def when(rec):
    return datetime.fromisoformat(rec["timestamp"].replace("Z", "+00:00")).timestamp()


def union(spans):
    total, reach = 0.0, float("-inf")
    for start, end in sorted(spans):
        total += max(0.0, end - max(start, reach))
        reach = max(reach, end)
    return total


calls, seen, versions = {}, set(), set()
notices, statuses = {}, Counter()
# Oldest file first, so a copied record is credited to the session it came from.
for path, session, sub in sorted(files(), key=lambda f: os.stat(f[0]).st_birthtime):
    for rec in records(path):
        if not rec.get("timestamp") or not rec.get("uuid") or rec["uuid"] in seen:
            continue
        seen.add(rec["uuid"])
        versions.add(version_of(rec))
        att = rec.get("attachment")
        said = text_of(att.get("prompt")) if isinstance(att, dict) and att.get("type") == "queued_command" else ""
        for b in blocks(rec):
            if b.get("type") == "tool_use" and b.get("id") not in calls:
                inp = b.get("input") if isinstance(b.get("input"), dict) else {}
                calls[b["id"]] = {
                    "tool": tool_name(b.get("name")), "start": when(rec), "end": None, "file": path, "tree": session,
                    "cmd": inp.get("command") if isinstance(inp.get("command"), str) else "", "inner": rec.get("ranByToolUseId") in calls,
                    "background": inp.get("run_in_background") is True, "answer": rec["message"].get("id"), "sub": sub}
            elif b.get("type") == "tool_result" and b.get("tool_use_id") in calls:
                c = calls[b["tool_use_id"]]
                c["end"] = when(rec)
                res = rec.get("toolUseResult")
                if isinstance(res, dict):
                    c["background"] = c["background"] or bool(res.get("backgroundTaskId")) or res.get("isAsync") is True
                    c["ms"] = res.get("durationMs")
            elif b.get("type") == "text":
                said += b.get("text", "") if rec.get("type") == "user" else ""
        for cid, status in NOTICE.findall(said):
            if cid not in notices:
                notices[cid] = when(rec)
                statuses[status] += 1

by_file = defaultdict(list)
for c in calls.values():
    by_file[c["file"]].append(c)
    cmd = c["cmd"]
    c["kind"] = ("wait tool" if c["tool"] in WAIT_TOOLS else "sleep loop" if LOOP.search(cmd) else
                 "sleep" if SLEEP.search(cmd) else "waiting command" if WAITER.search(cmd) else
                 "agent in the foreground" if c["tool"] == "Agent" and not c["background"] else "not waiting")
loose = Counter()
for group in by_file.values():
    group.sort(key=lambda c: c["start"])
    run = []
    counts = Counter(" ".join(c["cmd"].split()) for c in group if c["cmd"])
    loose["calls whose exact command ran 3 or more times in the file"] += sum(k for k in counts.values() if k >= 3)
    for c in group + [None]:
        # A pure wait between two checks does not break the row, and neither does the REPL call that carries them.
        if c and (c["kind"] == "wait tool" or c["tool"] == "REPL"):
            continue
        if run and (c is None or not c["cmd"] or " ".join(c["cmd"].split()) != " ".join(run[0]["cmd"].split())):
            if len(run) >= 3:
                loose["rows of 3 or more of the same command"] += 1
                for r in run:
                    r["kind"] = "repeated status command" if r["kind"] == "not waiting" else r["kind"]
            run = []
        if c and c["cmd"]:
            run.append(c)

done = [c for c in calls.values() if c["end"] is not None]
facts = Counter({"calls": len(calls), "calls with an end": len(done), "calls made inside another call": sum(c["inner"] for c in done),
                 "calls that end before they start": sum(c["end"] < c["start"] for c in done),
                 "calls longer than one hour": sum(c["end"] - c["start"] > 3600 for c in done),
                 "calls started in the background": sum(c["background"] for c in calls.values()),
                 "background calls with an end notice": sum(c["background"] and i in notices for i, c in calls.items())})
facts.update(loose)
for group in by_file.values():
    reach = float("-inf")
    for c in sorted((c for c in group if c["end"] is not None and c["tool"] not in ("REPL", "Poll")), key=lambda c: c["start"]):
        facts["calls that start while another call of the same file runs, REPL and Poll aside"] += c["start"] < reach
        reach = max(reach, c["end"])
# A sleep of two seconds before a long build is not two minutes of waiting, so compare the seconds asked for with the span.
asked = spent = 0.0
for c in done:
    if c["kind"] == "sleep" and not c["background"]:
        spent += c["end"] - c["start"]
        asked += min(sum(float(s) for s in re.findall(r"\bsleep\s+(\d+(?:\.\d+)?)\b", c["cmd"])), c["end"] - c["start"])
print(f"foreground sleeps without a loop: {spent / 3600:.1f} h in all, {asked / 3600:.1f} h of it asked for by the sleep itself")
print("versions seen:", len(versions - {None}))
show("facts", facts)
show("status in end notices", statuses)
timed = [(c["end"] - c["start"], c["ms"] / 1000) for c in done if isinstance(c.get("ms"), (int, float)) and not c["background"]]
gaps = sorted(a - b for a, b in timed)
if gaps:
    print(f"\nspan minus the program's own durationMs, {len(gaps)} calls: median {gaps[len(gaps) // 2]:.2f} s, 95th percentile {gaps[int(len(gaps) * .95)]:.2f} s")


def table(title, chosen):
    trees, kinds = defaultdict(list), defaultdict(lambda: defaultdict(list))
    plain, count = Counter(), Counter()
    for c in chosen:
        span = (c["start"], max(c["start"], c["end"]))
        trees[c["tree"]].append(span)
        kinds[c["kind"]][c["tree"]].append(span)
        plain[c["kind"]] += span[1] - span[0]
        count[c["kind"]] += 1
    print(f"\n{title}\n   calls   sum h  union h  kind")
    for kind, k in count.most_common():
        print(f"{k:>8} {plain[kind] / 3600:7.1f} {sum(union(s) for s in kinds[kind].values()) / 3600:8.1f}  {kind}")
    waiting = [s for kind, by in kinds.items() if kind != "not waiting" for s in by.items()]
    merged = defaultdict(list)
    for tree, spans in waiting:
        merged[tree] += spans
    print(f"{sum(count.values()) - count['not waiting']:>8} {(sum(plain.values()) - plain['not waiting']) / 3600:7.1f} {sum(union(s) for s in merged.values()) / 3600:8.1f}  all waiting")
    print(f"{sum(count.values()):>8} {sum(plain.values()) / 3600:7.1f} {sum(union(s) for s in trees.values()) / 3600:8.1f}  everything")
    everything = [s for spans in trees.values() for s in spans]
    print(f"{'':>8} {'':>7} {union(everything) / 3600:8.1f}  everything, one clock for the whole machine")
    return merged


table("all calls, union per session tree", done)
table("calls of main sessions only", [c for c in done if not c["sub"]])
background = [(c["tree"], c["start"], max(c["start"], notices[i])) for i, c in calls.items() if c["background"] and i in notices]
per_tree = defaultdict(list)
for tree, start, end in background:
    per_tree[tree].append((start, end))
print(f"\nbackground work from call to end notice: {len(background)} calls, sum {sum(e - s for _, s, e in background) / 3600:.1f} h, union per tree {sum(union(s) for s in per_tree.values()) / 3600:.1f} h")
