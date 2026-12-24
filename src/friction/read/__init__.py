"""What every reader yields, and what the readers share. Text of a session is used while its line is read and is never part of these."""
import collections
import glob
import json
import os
import re
from datetime import datetime
from typing import NamedTuple

WORKTREE = re.compile(r".*?/([^/]+)/\.(github|claude)/worktrees(/|$)")


class Session(NamedTuple):
    agent: str
    id: str
    parent: str | None
    project: str | None
    file: str
    times: list  # first and last record
    days: set  # local days with a record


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


class Answer(NamedTuple):
    agent: str
    project: str | None
    start: datetime
    tokens: tuple  # input, output, cache write, cache read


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


def read_lines(home, file, notes, take):
    """Give each record to take(record, line)."""
    line = None
    try:
        with open(os.path.join(home, file), "rb") as handle:
            for line, text in enumerate(handle, 1):
                if text.isspace():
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


def join(agent, calls, results):
    """Calls (session, project, tool, start, file, line) with their results (end, outcome, by, file, line)."""
    missing = (None, "unmarked", None, None, None)
    return [Call(agent, *call[:4], *results.get(name, missing)[:3], *call[4:], *results.get(name, missing)[3:]) for name, call in calls.items()]


def project_of(folder):
    if not folder:
        return None
    tree = WORKTREE.match(folder)
    return tree[1] if tree else os.path.basename(folder.rstrip("/")) or "/"


def tool_name(name):
    return name if re.fullmatch(r"[\w.:-]{1,200}", name) else "other"
