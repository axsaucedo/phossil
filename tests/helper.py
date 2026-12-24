"""Made-up Claude Code sessions, and the programs that the checks start."""
import contextlib
import itertools
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
KEYS = ROOT / "tests/keys"
PROFILE = ROOT / "friction.sb"
P = "-work-shop/"
FIELDS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
numbers = itertools.count(1)


def source(name):
    """Label a check with where its expected answer comes from."""
    def mark(check):
        check.source = name
        return check
    return mark


def record(kind, content, at, session="s1", cwd="/work/shop", **more):
    # A time without a date is on 2026-01-10, a Saturday. All times are UTC.
    at = at if "T" in at else f"2026-01-10T{at}:00.000Z"
    message = {"role": kind, "content": content, **more.pop("message", {})}
    return {"type": kind, "uuid": f"u{next(numbers)}", "timestamp": at, "sessionId": session, "cwd": cwd, "version": "2.1.0",
            "isSidechain": False, "message": message, **more}


def typed(text, at, **more):
    return record("user", text, at, origin={"kind": "human"}, entrypoint="cli", **more)


def answer(at, use=(0, 0, 0, 0), calls=(), name=None, **more):
    """One record of an answer. calls is a list of (id, tool) or (id, tool, input)."""
    name = name or f"m{next(numbers)}"
    content = [{"type": "tool_use", "id": c[0], "name": c[1], "input": c[2] if len(c) > 2 else {}} for c in calls]
    message = {"id": name, "model": "claude-opus-4-5", "usage": dict(zip(FIELDS, use)), **more.pop("message", {})}
    return record("assistant", content, at, message=message, requestId="r-" + name, **more)


def result(call, at, text="fine", error=False, denial=None, **more):
    if denial:
        more["toolDenialKind"] = denial
    block = {"type": "tool_result", "tool_use_id": call, "content": text, **({"is_error": True} if error else {})}
    return record("user", [block], at, **more)


def save(home, name, rows):
    """Write a session file. A row is a record, or bytes to write as they are."""
    path = home / ".claude/projects" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"".join(row if isinstance(row, bytes) else json.dumps(row, separators=(",", ":")).encode() + b"\n" for row in rows))
    return path


@contextlib.contextmanager
def home(files=None):
    (ROOT / "tmp").mkdir(exist_ok=True)
    folder = pathlib.Path(tempfile.mkdtemp(dir=ROOT / "tmp"))
    try:
        for name, rows in (files or {}).items():
            save(folder, name, rows)
        yield folder
    finally:
        shutil.rmtree(folder)


@contextlib.contextmanager
def published():
    """Both published sets, each in the folder that Claude Code would use."""
    with home() as folder:
        for name, project in (("blind", "-work-tidewater"), ("blind2", "-work-ferrydesk")):
            shutil.copytree(KEYS / name / "sessions", folder / ".claude/projects" / project)
        yield folder


def zone(tz):
    # None is the zone of the system. An empty TZ would mean UTC.
    return {"TZ": tz} if tz else {}


def start(folder, *args, tz="Europe/Berlin", inside=False):
    """Start friction as a person would and return what it did. Nothing of our own environment is passed on but PATH."""
    command = [sys.executable, "-B", "-m", "friction", *args, "--home", str(folder)]
    if inside:
        command = ["/usr/bin/sandbox-exec", "-f", str(PROFILE), *command]
    environment = {"PATH": os.environ["PATH"], "PYTHONPATH": str(ROOT / "src"), **zone(tz)}
    return subprocess.run(command, env=environment, capture_output=True, text=True, timeout=600)


def friction(folder, *args, **how):
    """The JSON of a command, over January 2026 unless the check says otherwise."""
    if not {"--since", "--until", "--days"} & set(args):
        args += ("--since", "2026-01-01", "--until", "2026-01-31")
    done = start(folder, *args, "--json", **how)
    if done.returncode:
        raise AssertionError(f"exit code {done.returncode}: {done.stderr}")
    return json.loads(done.stdout)


def rows(folder, *args, **how):
    return friction(folder, *args, **how)["rows"]


def total(table, *columns):
    return sum(row[column] for row in table for column in columns)


def ccusage(folder, *args, tz="Europe/Berlin"):
    """Tokens by day as ccusage counts them. The home is made up too, so no real session can be read by mistake."""
    environment = {"PATH": os.environ["PATH"], "HOME": str(folder), "CLAUDE_CONFIG_DIR": str(folder / ".claude"), "LOG_LEVEL": "0", **zone(tz)}
    done = subprocess.run(["/usr/bin/sandbox-exec", "-f", str(PROFILE), "ccusage", "claude", "daily", "--json", "--offline", *args], env=environment, cwd=folder,
                          capture_output=True, text=True, check=True, timeout=600)
    keys = ("inputTokens", "outputTokens", "cacheCreationTokens", "cacheReadTokens")
    return {day["date"]: [day[key] for key in keys] for day in json.loads(done.stdout)["daily"]}


def tokens(folder, *args, **how):
    """Tokens by day as friction counts them, in the shape of ccusage()."""
    return {row["day"]: [row[key] for key in ("input", "output", "cache_write", "cache_read")] for row in rows(folder, "tokens", *args, **how)}


def jq(program, files, *options):
    done = subprocess.run(["jq", *options, program, *map(str, files)], capture_output=True, text=True, check=True, timeout=120)
    return done.stdout
