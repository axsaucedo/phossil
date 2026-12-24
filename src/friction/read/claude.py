"""Claude Code: ~/.claude/projects/<folder>/<session>.jsonl, with subagents below <session>/subagents/."""
import json
import os
import re
from datetime import datetime

from friction.read import Answer, Call, Session

REFUSED = {"permission-rule": "rule", "automode-blocked": "classifier", "automode-unavailable": "nobody", "user-rejected": "owner"}
STOPPED = ("interrupted", "cancelled")
NOT_RUN = re.compile(r"\s*(<tool_use_error>)?\s*(This call has not run|This code was not run|Blocked)")
WORKTREE = re.compile(r".*?/([^/]+)/\.(github|claude)/worktrees(/|$)")
USAGE = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def read(home, since, notes):
    """Sessions, calls and answers of the files changed since then. What can't be read goes to notes."""
    sessions, calls, results, answers, seen = {}, {}, {}, {}, set()

    def take(record, file, line, session, parent):
        if record.get("type") not in ("user", "assistant"):
            return
        # All that can fail comes first, so a broken record leaves nothing half counted.
        at = datetime.fromisoformat(record["timestamp"]).astimezone()
        project, message, uuid = project_of(record.get("cwd")), record["message"], record.get("uuid")
        content = message.get("content")
        blocks = [block for block in content if isinstance(block, dict)] if isinstance(content, list) else []
        made = {block["id"]: tool_name(block["name"]) for block in blocks if block.get("type") == "tool_use"}
        ended = {block["tool_use_id"]: outcome(block, record.get("toolDenialKind")) for block in blocks if block.get("type") == "tool_result"}
        usage = message.get("usage") or {}
        tokens = tuple(usage.get(name) or 0 for name in USAGE)
        size, key = sum(tokens), (message.get("id") or uuid, record.get("requestId"))
        copy, known = uuid in seen, answers.get(key)

        found = sessions.setdefault(session, Session("claude", session, parent, project, file, [at, at], set()))
        found.times[:] = min(at, found.times[0]), max(at, found.times[1])
        found.days.add(at.date())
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

    for path, session, parent in files(home, since, notes):
        file, line = os.path.relpath(path, home), None
        try:
            with open(path, "rb") as handle:
                for line, text in enumerate(handle, 1):
                    if text.isspace():
                        continue
                    try:
                        take(json.loads(text), file, line, session, parent)
                    # One strange record must not stop the count. Its message can quote the record, so only the type is kept.
                    except Exception as error:
                        notes.append({"file": file, "line": line, "error": type(error).__name__})
        except OSError as error:
            notes.append({"file": file, "line": line, "error": type(error).__name__})

    missing = (None, "unmarked", None, None, None)
    joined = []
    for name, (session, project, tool, start, file, line) in calls.items():
        end, how, by, end_file, end_line = results.get(name, missing)
        joined.append(Call("claude", session, project, tool, start, end, how, by, file, line, end_file, end_line))
    return list(sessions.values()), joined, list(answers.values())


def files(home, since, notes):
    """(path, session, parent), ordered by the time of the first record."""
    root, found = os.path.join(home, ".claude", "projects"), []
    for folder, _, names in os.walk(root):
        for name in names:
            path = os.path.join(folder, name)
            try:
                if name.endswith(".jsonl") and os.path.getmtime(path) >= since.timestamp():
                    parts = os.path.relpath(path, root).split(os.sep)
                    above = parts[1] if "subagents" in parts else None
                    found.append((*first_record(path, above or name[:-6]), path, above))
            except OSError as error:
                notes.append({"file": os.path.relpath(path, home), "line": None, "error": type(error).__name__})
    for *_, path, above in sorted(found, key=lambda one: one[:3]):
        session = os.path.basename(path)[:-6]
        if above:
            session = session.removeprefix("agent-")
            try:
                with open(path[:-6] + ".meta.json", "rb") as handle:
                    above = json.load(handle).get("parentAgentId") or above
            except FileNotFoundError:
                pass
            except Exception as error:
                notes.append({"file": os.path.relpath(path[:-6] + ".meta.json", home), "line": None, "error": type(error).__name__})
        yield path, session, above


def first_record(path, own):
    """(time, is a copy). A copy starts at the same time as its origin, but names it, so it sorts after it."""
    with open(path, "rb") as handle:
        for text in handle:
            try:
                record = json.loads(text)
                if record["type"] in ("user", "assistant"):
                    return datetime.fromisoformat(record["timestamp"]).timestamp(), "forkedFrom" in record or record.get("sessionId") != own
            except Exception:
                continue  # read() meets this line again and tells of it
    return float("inf"), False


def project_of(folder):
    if not folder:
        return None
    tree = WORKTREE.match(folder)
    return tree[1] if tree else os.path.basename(folder.rstrip("/")) or "/"


def tool_name(name):
    return name if re.fullmatch(r"[\w.:-]{1,200}", name) else "other"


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
    return "not_run" if NOT_RUN.match(text or "") else "failed", None
