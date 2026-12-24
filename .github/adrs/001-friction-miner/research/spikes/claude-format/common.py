"""Shared reading for the Claude Code spikes. Opens session files for reading only.

Every script here prints counts and names from fixed lists. show() replaces any name
that is not on a list with "other", because a JSON key can be a path.
"""
import json
import os
import re
import sys
import time
from collections import Counter

ROOT = os.path.expanduser("~/.claude/projects")
DAYS = float(sys.argv[1]) if len(sys.argv) > 1 else 14

TOOLS = set("""Bash Read Edit Write MultiEdit NotebookEdit Glob Grep LS Agent Task TaskOutput BashOutput KillShell
TaskStop TaskCreate TaskUpdate TaskList TaskGet TodoWrite WebFetch WebSearch Skill ToolSearch AskUserQuestion
ExitPlanMode EnterPlanMode EnterWorktree ExitWorktree SendMessage Monitor ScheduleWakeup CronCreate CronDelete
CronList Workflow StructuredOutput REPL Poll LSP Artifact ListMcpResourcesTool ReadMcpResourceTool""".split())


def files(days=DAYS):
    """Session files touched in the last days, as (path, session key, is subagent)."""
    since = time.time() - days * 86400
    for folder, _, names in os.walk(ROOT):
        for name in names:
            path = os.path.join(folder, name)
            if not name.endswith(".jsonl") or os.path.getmtime(path) < since:
                continue
            parts = os.path.relpath(path, ROOT).split(os.sep)
            sub = "subagents" in parts
            yield path, (parts[1] if sub else name[:-6]), sub


def records(path, bad=None):
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                rec = json.loads(line)
            except ValueError:
                rec = None
            if isinstance(rec, dict):
                yield rec
            elif bad is not None:
                bad["lines that are not a JSON object"] += 1


def blocks(rec):
    """The content blocks of a message; a plain string counts as one text block."""
    msg = rec.get("message")
    content = msg.get("content") if isinstance(msg, dict) else None
    if isinstance(content, str):
        return [{"type": "text", "text": content}]
    return [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []


def text_of(value):
    """The text of a tool result, which is a string or a list of blocks."""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(b.get("text", "") for b in value if isinstance(b, dict) and isinstance(b.get("text"), str))
    return ""


def tool_name(name):
    if isinstance(name, str) and name.startswith("mcp__"):
        return "mcp"
    return name if name in TOOLS else "other"


def version_of(rec):
    v = rec.get("version")
    return v if isinstance(v, str) and re.fullmatch(r"\d+\.\d+\.\d+", v) else None


def show(title, counter, allowed=None):
    out = Counter()
    for key, n in counter.items():
        out[key if allowed is None or key in allowed else "other"] += n
    print(f"\n{title}")
    for key, n in out.most_common():
        print(f"  {n:>8}  {key}")
