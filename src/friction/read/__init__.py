"""What every reader yields, and what the readers share. Text of a session is used while its line is read and is never part of these."""
import collections
import glob
import json
import os
import re
from datetime import datetime
from typing import NamedTuple

from friction.rules import SHELLS, Signal, Work


class Session(NamedTuple):
    agent: str
    id: str
    parent: str | None
    project: str | None
    file: str
    times: list  # first and last record
    days: set  # local days with a record
    main: str | None = None  # the main session above this one, or its own id


class Call(NamedTuple):
    agent: str
    session: str
    project: str | None
    tool: str | None  # None: a refusal of Copilot, which names no call
    start: datetime
    end: datetime | None
    outcome: str  # ok, failed, refused, stopped, not_run or unmarked
    by: str | None  # who refused
    file: str
    line: int
    end_file: str | None
    end_line: int | None
    key: object = None
    outer: object = None  # the key of the script that made this call
    main: str | None = None  # the main session above this one
    kind: str | None = None
    target: str | None = None
    wait: str | None = None
    same: int | None = None
    cause: str | None = None
    masked: bool = False


class Begin(NamedTuple):
    """The start of a call, as its line tells it."""
    session: str
    project: str | None
    tool: str
    start: datetime
    file: str
    line: int
    work: Work
    outer: object = None


class End(NamedTuple):
    end: datetime | None = None
    outcome: str = "unmarked"
    by: str | None = None
    file: str | None = None
    line: int | None = None
    cause: str | None = None
    masked: bool = False
    background: bool = False


class Answer(NamedTuple):
    agent: str
    project: str | None
    start: datetime
    tokens: tuple  # input, output, cache write, cache read
    calls: list = ()  # keys of the calls it asked for


def files(home, patterns, since, notes, copied=lambda record, file: False):
    """Files changed since then, below home, ordered by the time of the first record. Of files that start together, the first to end is the origin."""
    found = []
    for file in (file for pattern in patterns for file in glob.glob(pattern, root_dir=home, recursive=True, include_hidden=True)):
        path = os.path.join(home, file)
        try:
            if os.path.getmtime(path) >= since.timestamp():
                with open(path, "rb") as handle:
                    record = first_record(handle)
                    found.append((when(record), copied(record, file), file))
        except OSError as error:
            notes.append(note(file, None, error))
    starts = collections.Counter(start for start, *_ in found)

    def order(one):
        start, copy, file = one
        if starts[start] == 1:
            return (start,)
        try:
            with open(os.path.join(home, file), "rb") as handle:
                end = when(first_record(reversed(handle.readlines())))
        except OSError:
            return (start,)  # deleted since; read_lines() tells of it
        # Whole copies end together too. Then the one that names another session is the copy.
        return start, end, copy, file

    return [file for *_, file in sorted(found, key=order)]


def first_record(lines):
    """The first record with a time."""
    for text in lines:
        try:
            record = json.loads(text)
            datetime.fromisoformat(record["timestamp"])
            return record
        except Exception:
            continue  # read_lines() meets this line again and tells of it
    return {}


def when(record):
    return datetime.fromisoformat(record["timestamp"]).timestamp() if record else float("inf")


def read_lines(home, file, notes, take, only=None):
    """Give each record to take(record, line), or only those of some lines."""
    line = None
    try:
        with open(os.path.join(home, file), "rb") as handle:
            for line, text in enumerate(handle, 1):
                if text.isspace() or only is not None and line not in only:
                    continue
                try:
                    take(json.loads(text), line)
                # One strange record must not stop the count.
                except Exception as error:
                    notes.append(note(file, line, error))
    except OSError as error:
        notes.append(note(file, line, error))


def note(file, line, error):
    # The message of an error can quote the record, so only its type is kept.
    return {"file": file, "line": line, "error": type(error).__name__}


def see(sessions, agent, name, parent, project, file, at):
    """A record of this session at this time."""
    found = sessions.setdefault(name, Session(agent, name, parent, project, file, [at, at], set()))
    found.times[:] = min(at, found.times[0]), max(at, found.times[1])
    found.days.add(at.date())
    if not found.project:
        sessions[name] = found._replace(project=project)


def join(agent, sessions, begins, ends, said):
    """The calls, and the signals that said holds as (name, key of the call, session, file, line, time). Each session learns its main one."""
    sessions.update({name: one._replace(main=main_of(sessions, name)) for name, one in sessions.items()})
    calls = {}
    for key, begin in begins.items():
        end, work = ends.get(key) or End(), begin.work
        cause = (end.cause or ("exit code only" if begin.tool in SHELLS else "other")) if end.outcome == "failed" else None
        calls[key] = Call(agent, begin.session, begin.project, begin.tool, begin.start, end.end, end.outcome, end.by, begin.file, begin.line, end.file, end.line, key, begin.outer,
                          main_of(sessions, begin.session), work.kind, work.target, None if end.background else work.wait, work.same, cause, end.masked and work.does)
    return list(calls.values()), [Signal(name, calls[key], session, main_of(sessions, session), *place) for name, key, session, *place in said if key in calls]


def main_of(sessions, name):
    for _ in range(50):  # a file can name itself as its parent
        if name not in sessions or not sessions[name].parent:
            break
        name = sessions[name].parent
    return name


def tool_name(name):
    return name if re.fullmatch(r"[\w.:-]{1,200}", name) else "other"
