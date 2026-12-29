"""Made-up sessions of all three agents, and the programs that the checks start."""
import contextlib
import datetime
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
COPILOT = ".copilot/session-state/"
CODEX = ".codex/sessions/2026/01/10/rollout-2026-01-10T12-00-00-"
FIELDS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
numbers = itertools.count(1)


def source(name):
    """Label a check with where its expected answer comes from."""
    def mark(check):
        check.source = name
        return check
    return mark


def utc(at):
    # A time without a date is on 2026-01-10, a Saturday. All times are UTC.
    return at if "T" in at else f"2026-01-10T{at}:00.000Z"


def record(kind, content, at, session="s1", cwd="/work/shop", **more):
    message = {"role": kind, "content": content, **more.pop("message", {})}
    return {"type": kind, "uuid": f"u{next(numbers)}", "timestamp": utc(at), "sessionId": session, "cwd": cwd, "version": "2.1.0",
            "isSidechain": False, "message": message, **more}


def typed(text, at, **more):
    return record("user", text, at, origin={"kind": "human"}, entrypoint="cli", **more)


def queued(text, at, kind="human"):
    """A message typed while the agent works."""
    return {"type": "attachment", "uuid": f"u{next(numbers)}", "timestamp": utc(at), "cwd": "/work/shop", "entrypoint": "cli",
            "attachment": {"type": "queued_command", "prompt": text, "origin": {"kind": kind}}}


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


def event(kind, at, agent=None, **data):
    """One record of Copilot. agent is the id of a subagent."""
    return {"type": kind, "id": f"e{next(numbers)}", "parentId": None, "timestamp": utc(at), "data": data, **({"agentId": agent} if agent else {})}


def opened(session, at, cwd="/work/shop"):
    return event("session.start", at, sessionId=session, version=1, context={"cwd": cwd})


def begun(call, at, tool="bash", agent=None, **data):
    return event("tool.execution_start", at, agent, toolCallId=call, toolName=tool, **{"arguments": {}, **data})


def ended(call, at, success=True, code=None, agent=None, **data):
    shell = {} if code is None else {"shellExecution": {"exitCode": code}}
    return event("tool.execution_complete", at, agent, toolCallId=call, success=success, **shell, **data)


def spent(use):
    # In Copilot the input holds what came from the cache and what went to it.
    return {"inputTokens": use[0] + use[2] + use[3], "outputTokens": use[1], "cacheWriteTokens": use[2], "cacheReadTokens": use[3], "reasoningTokens": 0}


def used(at, use, agent=None):
    return event("session.usage_record", at, agent, usage={"model": "gpt-5.1", **spent(use)})


def closed(at, **models):
    """A closing. Its totals run on from the start of the session."""
    return event("session.shutdown", at, shutdownType="routine", modelMetrics={name: {"requests": {"count": 1, "cost": 0}, "usage": spent(use)} for name, use in models.items()})


def entry(kind, at, **payload):
    """One record of Codex."""
    return {"timestamp": utc(at), "type": kind, "payload": payload}


def meta(session, at, parent=None, cwd="/work/shop"):
    link = {"parent_thread_id": parent, "forked_from_id": parent, "source": {"subagent": {"thread_spawn": {"parent_thread_id": parent}}}} if parent else {"source": "cli"}
    return entry("session_meta", at, id=session, cwd=cwd, cli_version="0.99.0", **link)


def asked(call, at, tool="exec", kind="custom_tool_call", **payload):
    """A call by the model. Codex says that every one of them is completed."""
    return entry("response_item", at, type=kind, call_id=call, name=tool, status="completed", **payload)


def told(call, at, text="Script completed", kind="custom_tool_call_output"):
    return entry("response_item", at, type=kind, call_id=call, output=[{"type": "input_text", "text": text}] if kind.startswith("custom") else text)


def command(call, at, status="completed", code=0, text="", seconds=2, run="true"):
    begin = int(datetime.datetime.fromisoformat(utc(at)).timestamp() * 1000)
    item = {"type": "CommandExecution", "id": call, "command": ["bash", "-lc", run], "status": status, "exit_code": code, "aggregated_output": text}
    end = datetime.datetime.fromtimestamp(begin / 1000 + seconds, datetime.timezone.utc)
    return entry("event_msg", end.isoformat(), type="item_completed", item=item, started_at_ms=begin, completed_at_ms=begin + 1000 * seconds)


def usage(use):
    # In Codex the input holds the cached part.
    return {"input_tokens": use[0] + use[2] + use[3], "cached_input_tokens": use[3], "cache_write_input_tokens": use[2], "output_tokens": use[1],
            "reasoning_output_tokens": 0, "total_tokens": sum(use)}


def count(at, last, total):
    info = {"total_token_usage": usage(total), **({"last_token_usage": usage(last)} if last else {})}
    return entry("event_msg", at, type="token_count", info=info)


def save(home, name, rows):
    """Write a session file. A row is a record, or bytes to write as they are. A name that starts with a dot is a path below the home."""
    path = home / ("" if name.startswith(".") else ".claude/projects") / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"".join(row if isinstance(row, bytes) else json.dumps(row, separators=(",", ":")).encode() + b"\n" for row in rows))
    return path


@contextlib.contextmanager
def home(files=None):
    (ROOT / "tmp").mkdir(exist_ok=True)
    folder = pathlib.Path(tempfile.mkdtemp(prefix="made-by-tests-", dir=ROOT / "tmp"))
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
    if not any(arg.startswith(("--since", "--until", "--days")) for arg in args):
        args += ("--since", "2026-01-01", "--until", "2026-01-31")
    done = start(folder, *args, "--json", **how)
    if done.returncode:
        raise AssertionError(f"exit code {done.returncode}: {done.stderr}")
    return json.loads(done.stdout)


def rows(folder, *args, **how):
    return friction(folder, *args, **how)["rows"]


def total(table, *columns):
    return sum(row[column] for row in table for column in columns)


def ccusage(folder, *args, tz="Europe/Berlin", agent="claude"):
    """Tokens by day as ccusage counts them. The home is made up too, so no real session can be read by mistake."""
    environment = {"PATH": os.environ["PATH"], "HOME": str(folder), "CLAUDE_CONFIG_DIR": str(folder / ".claude"),
                   "CODEX_HOME": str(folder / ".codex"), "COPILOT_HOME": str(folder / ".copilot"), "LOG_LEVEL": "0", **zone(tz)}
    done = subprocess.run(["/usr/bin/sandbox-exec", "-f", str(PROFILE), "ccusage", agent, "daily", "--json", "--offline", *args], env=environment, cwd=folder,
                          capture_output=True, text=True, check=True, timeout=600)
    keys = ("inputTokens", "outputTokens", "cacheCreationTokens", "cacheReadTokens")
    return {day["date"]: [day[key] for key in keys] for day in json.loads(done.stdout)["daily"]}


def tokens(folder, *args, **how):
    """Tokens by day as friction counts them, in the shape of ccusage()."""
    return {row["day"]: [row[key] for key in ("input", "output", "cache_write", "cache_read")] for row in rows(folder, "tokens", *args, **how)}


def jq(program, files, *options):
    done = subprocess.run(["jq", *options, program, *map(str, files)], capture_output=True, text=True, check=True, timeout=120)
    return done.stdout
