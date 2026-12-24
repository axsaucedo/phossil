"""What each command counts. Each takes sessions, calls and answers of the period and gives rows."""
import collections
import datetime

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


COMMANDS = {"sessions": sessions, "calls": calls, "refusals": refusals, "tokens": tokens}
