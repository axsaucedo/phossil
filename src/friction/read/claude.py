"""Claude Code: ~/.claude/projects/<folder>/<session>.jsonl, with subagents below <session>/subagents/."""
import json
import os
import re
from datetime import datetime

from friction.read import Answer, Begin, End, files, join, note, read_lines, see, tool_name
from friction.rules import STOP, Talk, look, project_of, work

REFUSED = {"permission-rule": "rule", "automode-blocked": "classifier", "automode-unavailable": "nobody", "user-rejected": "owner"}
STOPPED = ("interrupted", "cancelled")
# Files from before toolDenialKind have only the sentence that the program writes.
OWNER = re.compile(r"\s*The user doesn't want to (proceed|take this action)")
NOT_RUN = re.compile(r"\s*(<tool_use_error>)?\s*(This call has not run|This code was not run|Blocked)")
USAGE = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def read(home, since, notes):
    """Sessions, calls, answers, and stops and corrections, of the files changed since then. What can't be read goes to notes."""
    sessions, calls, results, answers, asked, said, seen = {}, {}, {}, {}, {}, [], set()

    def take(record, line):
        talk = record.get("type") in ("user", "assistant")
        if not talk and not record.get("timestamp"):
            return
        # All that can fail comes first, so a broken record leaves nothing half counted.
        at = datetime.fromisoformat(record["timestamp"]).astimezone()
        folder, message, uuid, outer = record.get("cwd"), record["message"] if talk else {}, record.get("uuid"), record.get("ranByToolUseId")
        project, blocks = project_of(folder), blocks_of(message)
        made = {}
        for block in (block for block in blocks if block.get("type") == "tool_use"):
            tool, given = tool_name(block["name"]), block.get("input")
            behind = isinstance(given, dict) and given.get("run_in_background") in (True, "true")
            made[block["id"]] = Begin(session, project, tool, at, file, line, work(tool, given, folder, behind), outer)
        answered = record.get("toolUseResult")
        behind = isinstance(answered, dict) and bool(answered.get("backgroundTaskId") or answered.get("isAsync") is True)
        ended = {}
        for block in (block for block in blocks if block.get("type") == "tool_result"):
            words = words_of(block.get("content"))
            how, by = outcome(block, words, record.get("toolDenialKind"))
            ended[block["tool_use_id"]] = End(at, how, by, file, line, *look(words, how), behind)
        stopped = record.get("type") == "user" and words_of(message.get("content")).startswith(STOP)
        words = typed(record, blocks) if not parent and not stopped else None
        hash(outer)
        usage = message.get("usage") or {}
        tokens = tuple(usage.get(name) or 0 for name in USAGE)
        size, key = sum(tokens), (message.get("id") or uuid, record.get("requestId"))
        copy, known = uuid in seen, answers.get(key)

        see(sessions, "claude", session, parent, project, file, at)
        # A copied part is history too: the owner can speak about its calls.
        talked.calls += [(name, begin.work.kind, begin.work.target) for name, begin in made.items()]
        about = talked.stop() if stopped else words and talked.says(words, lambda name: name in results and results[name].outcome == "refused")
        if copy:
            return
        if uuid:
            seen.add(uuid)
        if about:
            said.append(("stopped" if stopped else "corrected", about, session, file, line, at))
        asked.setdefault(key, []).extend(name for name in made if name not in calls)
        for name, begin in made.items():
            calls.setdefault(name, begin)
        for name, end in ended.items():
            results.setdefault(name, end)
        # An answer is written several times while it grows. The largest record counts, the first of equal ones.
        if size > (sum(known.tokens) if known else 0):
            answers[key] = Answer("claude", project, at, tokens, asked[key])

    for file in files(home, [".claude/projects/**/*.jsonl"], since, notes, copied):
        (session, parent), talked = names(home, file, notes), Talk()
        read_lines(home, file, notes, take)
    calls, said = join("claude", sessions, calls, results, said)
    return list(sessions.values()), calls, list(answers.values()), said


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


def outcome(block, text, denial):
    """(outcome, who refused) of a result."""
    if denial in STOPPED:
        return "stopped", None
    if denial:
        return "refused", REFUSED.get(denial, "other")
    if block.get("is_error") is not True:
        return "ok", None
    if OWNER.match(text):
        return "refused", "owner"
    return "not_run" if NOT_RUN.match(text) else "failed", None


def blocks_of(message):
    content = message.get("content")
    return [block for block in content if isinstance(block, dict)] if isinstance(content, list) else []


def words_of(content):
    """The text of a message or of a result, which is a string or a list of blocks."""
    if isinstance(content, list):
        return "\n".join(part["text"] for part in content if isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str))
    return content if isinstance(content, str) else ""


def typed(record, blocks):
    """What the owner typed on this line of a main session, or None."""
    origin, queued = record.get("origin"), record.get("attachment")
    if record.get("entrypoint", "cli") != "cli" or record.get("isMeta") or record.get("isCompactSummary"):
        return None
    if record.get("type") == "attachment" and isinstance(queued, dict) and queued.get("type") == "queued_command":
        return words_of(queued.get("prompt")) if (queued.get("origin") or {}).get("kind") == "human" and not queued.get("isMeta") else None
    if record.get("type") != "user" or origin and origin.get("kind") != "human" or any(block.get("type") == "tool_result" for block in blocks):
        return None
    return words_of(record["message"].get("content"))


def text(record, key, signal=None):
    """The text behind a pointer: the command, the output of this call, or the message."""
    if record.get("type") == "attachment":
        return words_of(record["attachment"].get("prompt"))
    for block in blocks_of(record["message"]):
        if block.get("type") == "tool_use" and block.get("id") == key:
            return block["input"].get("command") or json.dumps(block["input"], ensure_ascii=False)
        if block.get("type") == "tool_result" and block.get("tool_use_id") == key:
            return words_of(block.get("content"))
    return words_of(record["message"].get("content"))
