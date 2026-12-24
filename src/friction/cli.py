"""The command line: options, period, and rows as JSON or as text."""
import argparse
import datetime
import json
import os
import sys

from friction import rules, tables
from friction.read import claude, codex, copilot, read_lines

READERS = {"claude": claude, "copilot": copilot, "codex": codex}
SHOWN = 30
NOTES = {"UnmarkedCodexCalls": "Codex calls carry no mark of how they ended", "OutputTokensOfNoCall": "output tokens belong to no call",
         "OutputTokensOfCallsWithoutSignal": "output tokens belong to calls without a signal"}


def day(text):
    return datetime.date.fromisoformat(text)


def positive(text):
    number = int(text)
    if number < 1:
        raise ValueError
    return number


def options(args):
    parser = argparse.ArgumentParser(prog="friction", allow_abbrev=False, description="Count what goes wrong in local agent sessions. Reads only.")
    parser.add_argument("command", choices=[*tables.COMMANDS, "groups", "show"])
    parser.add_argument("id", nargs="*", help="for show: the id of a group, or several")
    parser.add_argument("--home", default=os.path.expanduser("~"), help="folder that holds .claude, .codex and .copilot")
    parser.add_argument("--since", type=day, help="first day; not together with --days")
    parser.add_argument("--until", type=day, default=datetime.date.today(), help="last day, inclusive (today)")
    parser.add_argument("--days", type=positive, help="number of days that end with --until (14)")
    parser.add_argument("--agent", choices=READERS)
    parser.add_argument("--project")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--signal", choices=rules.SIGNALS, help="for groups: only those that have this signal")
    parser.add_argument("--text", action="store_true", help="for show: print the text of the session too")
    chosen = parser.parse_intermixed_args(args)
    if bool(chosen.id) != (chosen.command == "show"):
        parser.error("show takes the id of a group, and no other command takes one")
    if chosen.text and chosen.command != "show" or chosen.signal and chosen.command != "groups":
        parser.error("--text is for show and --signal is for groups")
    if chosen.days and chosen.since:
        parser.error("--days and --since exclude each other")
    if not os.path.isdir(chosen.home):
        parser.error("--home is no folder")
    try:
        chosen.since = chosen.since or chosen.until - datetime.timedelta(days=(chosen.days or 14) - 1)
    except OverflowError:
        parser.error("--days is too large")
    if chosen.since > chosen.until:
        parser.error("--since is after --until")
    return chosen


def main(args=None):
    chosen = options(args)
    since, until, notes = chosen.since, chosen.until, []
    midnight = datetime.datetime.combine(since, datetime.time())
    sessions, calls, answers, signals = [], [], [], []
    for agent, reader in READERS.items():
        if chosen.agent in (None, agent):
            for have, more in zip((sessions, calls, answers, signals), reader.read(chosen.home, midnight, notes)):
                have += more

    def mine(one):
        return chosen.project in (None, one.project)

    def inside(one):
        return mine(one) and since <= one.start.date() <= until

    answers = [one for one in answers if inside(one)]
    # Rows of calls are judged whole, also where they begin before the period.
    if chosen.command in ("groups", "show"):
        signals = [one for one in [*signals, *rules.signals(calls)] if inside(one.call)]
    if chosen.command == "groups":
        rows = tables.groups(signals, share := rules.split(answers, calls))
        spent, shared, grouped = sum(one.tokens[1] for one in answers), share.total(), sum(row["tokens"] for row in rows)
        notes += [{"file": None, "line": None, "error": name, "count": count}
                  for name, count in (("OutputTokensOfNoCall", spent - shared), ("OutputTokensOfCallsWithoutSignal", shared - grouped))]
        rows = [row for row in rows if chosen.signal in (None, *row["signals"])]
    elif chosen.command == "show":
        found = tables.show(signals, chosen.id)
        if {tables.group_id(one.call.kind, one.call.target) for one in found} != set(chosen.id):
            sys.exit("friction: no group with this id in this period")
        rows = [{"signal": one.name, "session": one.session, "file": one.file, "line": one.line} for one in found]
        if chosen.text:
            for row, text in zip(rows, texts(chosen.home, found, notes)):
                row["text"] = text
    else:
        sessions = [one for one in sessions if mine(one) and any(since <= day <= until for day in one.days)]
        calls = [one for one in (rules.with_status(calls) if chosen.command == "waiting" else calls) if inside(one)]
        rows = tables.COMMANDS[chosen.command](sessions, calls, answers)
    unmarked = sum(call.agent == "codex" and call.outcome == "unmarked" and inside(call) for call in calls)
    if unmarked:
        notes.append({"file": None, "line": None, "error": "UnmarkedCodexCalls", "count": unmarked})
    try:
        if chosen.json:
            print(json.dumps({"period": {"since": str(since), "until": str(until)}, "rows": rows, "notes": notes}))
        else:
            print(f"{chosen.command}, {since} to {until}")
            show(chosen.command, rows, notes)
        sys.stdout.flush()
    except BrokenPipeError:
        os._exit(0)  # the reader, such as head, has seen enough


def texts(home, signals, notes):
    """The text behind each signal, read from the session files now. Each file is opened once."""
    found, wanted = {}, {}
    for number, one in enumerate(signals):
        wanted.setdefault(one.file, {}).setdefault(one.line, []).append((number, one))
    for file, lines in wanted.items():
        def take(record, line):
            for number, one in lines.get(line, ()):
                found[number] = READERS[one.call.agent].text(record, one.call.key, one.name)
        read_lines(home, file, notes, take, lines)
    return [found.get(number) for number in range(len(signals))]


def show(command, rows, notes):
    if not rows:
        print("nothing found")
    elif command == "show":
        for row in rows:
            print(f"{row['signal']}  {printable(row['session'])}  {printable(row['file'])}:{row['line']}")
            if row.get("text"):
                print("\n".join("    " + escaped(line) for line in row["text"].split("\n")))
    else:
        table_of(command, rows)
    if command in ("groups", "show"):
        print("stopped and corrected are upper bounds: a program or another agent can cause them")
    if command == "groups":
        print("tokens are output tokens, shared out among calls by our own rule: an estimate")
    for note in notes:
        if "count" in note:
            print(f"{note['count']:,} {NOTES[note['error']]}")
    notes = [note for note in notes if "count" not in note]
    if notes:
        print(f"{len(notes)} records could not be read:")
        for note in notes[:5]:
            print(f"  {printable(note['file'])}:{note['line'] or ''} {note['error']}")
        if len(notes) > 5:
            print("  the rest: --json")


def table_of(command, rows):
    names = [name for name in rows[0] if name not in ("file", "projects", "evidence")]
    table = [names] + [[cell(name, row[name]) for name in names] for row in rows[:SHOWN]]
    numbers = [name for name in names if isinstance(rows[0][name], (int, float))]
    # Hours overlap and a session can be in many groups, so those are not added up.
    if command not in ("waiting", "groups"):
        table.append(["total" if name == names[0] else cell(name, sum(row[name] for row in rows)) if name in numbers else "" for name in names])
    widths = [max(map(len, column)) for column in zip(*table)]
    for line in table:
        print("  ".join(text.rjust(width) if name in numbers else text.ljust(width) for name, text, width in zip(names, line, widths)).rstrip())
    if len(rows) > SHOWN:
        print(f"{len(rows) - SHOWN} more rows, see --json")


def cell(name, value):
    if value is None:
        return "-"
    if isinstance(value, dict):
        return ", ".join(f"{key} {count}" for key, count in value.items()) or "-"
    if isinstance(value, list):
        return ", ".join(value)
    if isinstance(value, float) or name == "hours":
        return f"{value:.2f}"
    if isinstance(value, int):
        return f"{value:,}"
    if name in ("session", "parent"):
        return printable(value[:8])
    return value[:16].replace("T", " ") if name in ("start", "end") else printable(value)


def printable(text):
    return "".join(letter if letter.isprintable() else "?" for letter in text)


def escaped(text):
    return "".join(letter if letter.isprintable() else letter.encode("unicode_escape", "backslashreplace").decode() for letter in text)
