"""report and compare against the commands they are made of, on real sessions. Prints names and equal or not, through compare()."""
import concurrent.futures
import datetime
import json
import pathlib

from helper import start

HOME = pathlib.Path.home()
COMMANDS = ("sessions", "calls", "refusals", "waiting", "tokens", "groups")


def run(args):
    done = start(HOME, *args, tz=None)
    if done.returncode:
        raise SystemExit(f"friction {args[0]} failed")
    return done.stdout


def counts(said):
    # A line that a running agent has half written comes and goes, so records that can't be read are left out.
    return sorted((note["error"], note["count"]) for note in said["notes"] if "count" in note)


def closed(row, until):
    # A session that still runs ends later each time one looks.
    return {**row, "end": "later"} if row.get("end", "")[:10] > str(until) else row


def side(row):
    return row["sessions"], row["events"]


def mains(table):
    """The main sessions above these, by following the parents."""
    parents = {(row["agent"], row["session"]): row["parent"] for row in table}

    def top(agent, name):
        for _ in range(20):
            name = parents.get((agent, name)) or name
        return agent, name
    return len({top(*one) for one in parents})


def check(compare, since, until):
    middle = since + datetime.timedelta(days=(until - since).days // 2)
    weeks = [(since, middle), (middle + datetime.timedelta(days=1), until)]
    period = ("--since", str(since), "--until", str(until))
    asked = [("report", "--json", *period), ("report", *period), *((name, "--json", *period) for name in COMMANDS),
             ("compare", "--json", "--before", "{}..{}".format(*weeks[0]), "--after", "{}..{}".format(*weeks[1])),
             *((name, "--json", "--since", str(a), "--until", str(b)) for a, b in weeks for name in ("groups", "sessions"))]
    # Two at once, since others share the machine.
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        said, page, *rest = pool.map(run, asked)
    said, (*single, compared, groups, sessions, later, more) = json.loads(said), map(json.loads, rest)
    for name, one in zip(COMMANDS, single):
        compare(f"report: rows of {name}", [closed(row, until) for row in said[name]], [closed(row, until) for row in one["rows"]])
    compare("report: notes with a count, groups", counts(said), counts(single[-1]))
    compare("report: the page has at most 60 lines", len(page.splitlines()) <= 60, True)
    for name, table, listed in (("before", groups, sessions), ("after", later, more)):
        ours = {row["id"]: side(row[name]) for row in compared["rows"] if row[name]["events"]}
        compare(f"compare: sessions and events {name}, groups of that week", ours, {row["id"]: side(row) for row in table["rows"]})
        number = mains(listed["rows"])
        compare(f"compare: per 100 main sessions {name}, sessions of that week", all(abs(row[name]["per_100"] * number - 100 * row[name]["sessions"]) < 1e-6 * number for row in compared["rows"]), True)
