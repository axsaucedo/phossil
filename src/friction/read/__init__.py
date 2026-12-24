"""What every reader yields. Text of a session is used while its line is read and is never part of these."""
from datetime import datetime
from typing import NamedTuple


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
    tool: str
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
