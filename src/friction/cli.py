"""The command line: options, period, and rows as JSON or as text."""
import argparse
import datetime
import json
import os
import sys

from friction.read import claude, codex, copilot
from friction.tables import COMMANDS

READERS = {"claude": claude.read, "copilot": copilot.read, "codex": codex.read}
SHOWN = 30


def day(text):
    return datetime.date.fromisoformat(text)


def positive(text):
    number = int(text)
    if number < 1:
        raise ValueError
    return number


def options(args):
    parser = argparse.ArgumentParser(prog="friction", allow_abbrev=False, description="Count what goes wrong in local agent sessions. Reads only.")
    parser.add_argument("command", choices=COMMANDS)
    parser.add_argument("--home", default=os.path.expanduser("~"), help="folder that holds .claude, .codex and .copilot")
    parser.add_argument("--since", type=day, help="first day; --days is not used then")
    parser.add_argument("--until", type=day, default=datetime.date.today(), help="last day, inclusive (today)")
    parser.add_argument("--days", type=positive, default=14, help="number of days that end with --until (14)")
    parser.add_argument("--agent", choices=READERS)
    parser.add_argument("--project")
    parser.add_argument("--json", action="store_true")
    chosen = parser.parse_args(args)
    try:
        chosen.since = chosen.since or chosen.until - datetime.timedelta(days=chosen.days - 1)
    except OverflowError:
        parser.error("--days is too large")
    if chosen.since > chosen.until:
        parser.error("--since is after --until")
    return chosen


def main(args=None):
    chosen = options(args)
    since, until, notes = chosen.since, chosen.until, []
    midnight = datetime.datetime.combine(since, datetime.time())
    sessions, calls, answers = [], [], []
    for agent, read in READERS.items():
        if chosen.agent in (None, agent):
            for have, more in zip((sessions, calls, answers), read(chosen.home, midnight, notes)):
                have += more

    def mine(one):
        return chosen.project in (None, one.project)

    sessions = [one for one in sessions if mine(one) and any(since <= day <= until for day in one.days)]
    calls = [one for one in calls if mine(one) and since <= one.start.date() <= until]
    answers = [one for one in answers if mine(one) and since <= one.start.date() <= until]
    unmarked = sum(call.agent == "codex" and call.outcome == "unmarked" for call in calls)
    if unmarked:
        notes.append({"file": None, "line": None, "error": "UnmarkedCodexCalls", "count": unmarked})
    rows = COMMANDS[chosen.command](sessions, calls, answers)
    try:
        if chosen.json:
            print(json.dumps({"period": {"since": str(since), "until": str(until)}, "rows": rows, "notes": notes}))
        else:
            print(f"{chosen.command}, {since} to {until}")
            show(rows, notes)
        sys.stdout.flush()
    except BrokenPipeError:
        os._exit(0)  # the reader, such as head, has seen enough


def show(rows, notes):
    if not rows:
        print("nothing found")
    else:
        names = [name for name in rows[0] if name != "file"]
        table = [names] + [[cell(name, row[name]) for name in names] for row in rows[:SHOWN]]
        sums = {name: sum(row[name] for row in rows) for name in names if isinstance(rows[0][name], int)}
        table.append(["total" if name == names[0] else cell(name, sums.get(name, "")) for name in names])
        widths = [max(map(len, column)) for column in zip(*table)]
        for line in table:
            print("  ".join(text.rjust(width) if name in sums else text.ljust(width) for name, text, width in zip(names, line, widths)).rstrip())
        if len(rows) > SHOWN:
            print(f"{len(rows) - SHOWN} more rows, see --json")
    for note in notes:
        if "count" in note:
            print(f"{note['count']:,} Codex calls carry no mark of how they ended")
    notes = [note for note in notes if "count" not in note]
    if notes:
        print(f"{len(notes)} records could not be read:")
        for note in notes[:5]:
            print(f"  {printable(note['file'])}:{note['line'] or ''} {note['error']}")
        if len(notes) > 5:
            print("  the rest: --json")


def cell(name, value):
    if value is None:
        return "-"
    if isinstance(value, int):
        return f"{value:,}"
    if name in ("session", "parent"):
        return printable(value[:8])
    return value[:16].replace("T", " ") if name in ("start", "end") else printable(value)


def printable(text):
    return "".join(letter if letter.isprintable() else "?" for letter in text)
