"""What each command counts. Each takes sessions, calls and answers of the period and gives rows. groups and show take signals."""
import collections
import datetime
import hashlib

OUTCOMES = ("ok", "failed", "refused", "stopped", "not_run", "unmarked")


def sessions(found, calls, answers):
    count = collections.Counter((call.agent, call.session) for call in calls if call.tool)
    return [{"agent": one.agent, "session": one.id, "parent": one.parent, "project": one.project,
             "start": one.times[0].isoformat(timespec="seconds"), "end": one.times[1].isoformat(timespec="seconds"),
             "calls": count[one.agent, one.id], "file": one.file} for one in sorted(found, key=lambda one: (one.times[0], one.id), reverse=True)]


def calls(found, calls, answers):
    table = collections.defaultdict(collections.Counter)
    for call in calls:
        if not call.tool:
            continue  # a refusal that names no call
        monday = call.start.date() - datetime.timedelta(days=call.start.weekday())
        table[call.agent, call.project, call.tool, str(monday)][call.outcome] += 1
    rows = [{**dict(zip(("agent", "project", "tool", "week"), key)), "calls": count.total(), **{name: count[name] for name in OUTCOMES}}
            for key, count in table.items()]
    # Newest week first, then most calls, then by name, so equal rows never change places.
    rows.sort(key=lambda row: (row["agent"], row["project"] or "", row["tool"]))
    return sorted(rows, key=lambda row: (row["week"], row["calls"]), reverse=True)


def refusals(found, calls, answers):
    count = collections.Counter((call.agent, call.project, call.tool, call.by) for call in calls if call.outcome == "refused")
    return [{**dict(zip(("agent", "project", "tool", "by"), key)), "count": number} for key, number in sorted(count.items(), key=lambda one: (-one[1], str(one[0])))]


def tokens(found, calls, answers):
    table = collections.defaultdict(lambda: [0, 0, 0, 0])
    for answer in answers:
        key = answer.agent, str(answer.start.date())
        table[key] = [a + b for a, b in zip(table[key], answer.tokens)]
    return [{"agent": agent, "day": day, **dict(zip(("input", "output", "cache_write", "cache_read"), use))} for (agent, day), use in sorted(table.items())]


def waiting(found, calls, answers):
    table = collections.defaultdict(list)
    for call in calls:
        if call.wait:
            table[call.agent, call.wait].append(call)
            if call.wait != "owner":
                table[call.agent, "all"].append(call)
    rows = [{"agent": agent, "kind": kind, "calls": len(mine), "hours": hours(mine)} for (agent, kind), mine in table.items()]
    return sorted(rows, key=lambda row: (row["agent"], row["kind"] == "all", -row["hours"], row["kind"]))


def hours(calls):
    """Hours that the calls take. Those of a session and its subagents that overlap count once."""
    spans = collections.defaultdict(list)
    for call in calls:
        if call.end:
            spans[call.agent, call.main].append((call.start.timestamp(), call.end.timestamp()))
    total = 0
    for row in spans.values():
        reach = 0
        for start, end in sorted(row):
            total += max(0, end - max(start, reach))
            reach = max(reach, end)
    return total / 3600


def group_id(kind, target):
    return hashlib.sha256(f"{kind}\t{target}".encode(errors="replace")).hexdigest()[:8]


def by_group(signals):
    table = collections.defaultdict(list)
    for signal in sorted(signals, key=lambda one: (one.at, one.file, one.line, one.name)):
        table[signal.call.kind, signal.call.target].append(signal)
    return table


def groups(signals, share):
    """share holds the output tokens of each call."""
    rows = []
    for (kind, target), mine in by_group(signals).items():
        calls = {(one.call.agent, one.call.key): one.call for one in mine}
        rows.append({"id": group_id(kind, target), "kind": kind, "target": target, "sessions": len({(one.call.agent, one.main) for one in mine}), "events": len(mine),
                     "signals": dict(collections.Counter(one.name for one in mine).most_common()),
                     "causes": dict(collections.Counter(one.call.cause for one in mine if one.name == "failed").most_common()),
                     "agents": sorted({call.agent for call in calls.values()}), "projects": sorted({call.project for call in calls.values() if call.project}),
                     "hours": hours(calls.values()), "tokens": sum(share[key] for key in calls), "evidence": [{"file": one.file, "line": one.line} for one in mine[:5]]})
    return sorted(rows, key=lambda row: (-row["sessions"], -row["events"], row["target"], row["kind"]))


def main_sessions(sessions, calls):
    """How many there are. A call can be in a project that its session is not listed under."""
    return len({(one.agent, one.main) for one in [*sessions, *calls] if one.main})


def compare(before, after):
    """Each side is its signals and its number of main sessions."""
    sides = []
    for signals, number in (before, after):
        sides.append(collections.defaultdict(lambda: {"sessions": 0, "events": 0, "per_100": 0.0}))
        for key, mine in by_group(signals).items():
            sessions = len({(one.call.agent, one.main) for one in mine})
            sides[-1][key] = {"sessions": sessions, "events": len(mine), "per_100": 100 * sessions / number}
    rows = [{"id": group_id(*key), "kind": key[0], "target": key[1], "before": sides[0][key], "after": sides[1][key]} for key in {**sides[0], **sides[1]}]
    # Equal changes can differ in the last digit of a float.
    return sorted(rows, key=lambda row: (-round(abs(row["after"]["per_100"] - row["before"]["per_100"]), 9), row["target"], row["kind"]))


def show(signals, names):
    """The signals of the groups with these ids."""
    return [one for key, mine in by_group(signals).items() if group_id(*key) in names for one in mine]


COMMANDS = {"sessions": sessions, "calls": calls, "refusals": refusals, "tokens": tokens, "waiting": waiting}
