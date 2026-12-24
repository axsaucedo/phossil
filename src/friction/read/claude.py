"""Claude Code: ~/.claude/projects/<folder>/<session>.jsonl, with subagents below <session>/subagents/."""
import json
import os
import re
from datetime import datetime

from friction.read import Answer, files, join, note, project_of, read_lines, see, tool_name

REFUSED = {"permission-rule": "rule", "automode-blocked": "classifier", "automode-unavailable": "nobody", "user-rejected": "owner"}
STOPPED = ("interrupted", "cancelled")
# Files from before toolDenialKind have only the sentence that the program writes.
OWNER = re.compile(r"\s*The user doesn't want to (proceed|take this action)")
NOT_RUN = re.compile(r"\s*(<tool_use_error>)?\s*(This call has not run|This code was not run|Blocked)")
USAGE = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def read(home, since, notes):
    """Sessions, calls and answers of the files changed since then. What can't be read goes to notes."""
    sessions, calls, results, answers, seen = {}, {}, {}, {}, set()

    def take(record, line):
        talk = record.get("type") in ("user", "assistant")
        if not talk and not record.get("timestamp"):
            return
        # All that can fail comes first, so a broken record leaves nothing half counted.
        at = datetime.fromisoformat(record["timestamp"]).astimezone()
        project, message, uuid = project_of(record.get("cwd")), record["message"] if talk else {}, record.get("uuid")
        content = message.get("content")
        blocks = [block for block in content if isinstance(block, dict)] if isinstance(content, list) else []
        made = {block["id"]: tool_name(block["name"]) for block in blocks if block.get("type") == "tool_use"}
        ended = {block["tool_use_id"]: outcome(block, record.get("toolDenialKind")) for block in blocks if block.get("type") == "tool_result"}
        usage = message.get("usage") or {}
        tokens = tuple(usage.get(name) or 0 for name in USAGE)
        size, key = sum(tokens), (message.get("id") or uuid, record.get("requestId"))
        copy, known = uuid in seen, answers.get(key)

        see(sessions, "claude", session, parent, project, file, at)
        if copy:
            return
        if uuid:
            seen.add(uuid)
        for name, tool in made.items():
            calls.setdefault(name, (session, project, tool, at, file, line))
        for name, how in ended.items():
            results.setdefault(name, (at, *how, file, line))
        # An answer is written several times while it grows. The largest record counts, the first of equal ones.
        if size > (sum(known.tokens) if known else 0):
            answers[key] = Answer("claude", project, at, tokens)

    for file in files(home, [".claude/projects/**/*.jsonl"], since, notes, copied):
        session, parent = names(home, file, notes)
        read_lines(home, file, notes, take)
    return list(sessions.values()), join("claude", calls, results), list(answers.values())


def main_session(file):
    """The session whose folder holds this file of a subagent, or None."""
    parts = file.split(os.sep)
    return parts[3] if "subagents" in parts else None


def copied(record, file):
    own = main_session(file) or os.path.basename(file)[:-6]
    return "forkedFrom" in record or record.get("sessionId", own) != own


def names(home, file, notes):
    """(session, parent) of a file."""
    session, above = os.path.basename(file)[:-6], main_session(file)
    if above:
        session, about = session.removeprefix("agent-"), file[:-6] + ".meta.json"
        try:
            with open(os.path.join(home, about), "rb") as handle:
                above = json.load(handle).get("parentAgentId") or above
        except FileNotFoundError:
            pass
        except Exception as error:
            notes.append(note(about, None, error))
    return session, above


def outcome(block, denial):
    """(outcome, who refused) of a result."""
    if denial in STOPPED:
        return "stopped", None
    if denial:
        return "refused", REFUSED.get(denial, "other")
    if block.get("is_error") is not True:
        return "ok", None
    text = block.get("content")
    if isinstance(text, list):
        text = next((part["text"] for part in text if part.get("type") == "text"), "")
    if OWNER.match(text or ""):
        return "refused", "owner"
    return "not_run" if NOT_RUN.match(text or "") else "failed", None
