"""Codex: ~/.codex/sessions/<year>/<month>/<day>/rollout-<time>-<session>.jsonl, and archived_sessions/."""
import os
import re
import shlex
from datetime import datetime

from friction.read import Answer, Begin, End, files, join, read_lines, see, tool_name
from friction.rules import Talk, look, project_of, work

STATUS = {"completed": "ok", "failed": "failed", "declined": "refused"}


def read(home, since, notes):
    """Sessions, calls, answers, and stops and corrections, of the files changed since then. What can't be read goes to notes."""
    sessions, calls, results, answers, totals, compactions, said, heard = {}, {}, {}, [], {}, set(), [], set()

    def read_file(file):
        # The first head of a file is its own. A second one is the parent's.
        head, session, parent, origin, folder, before, waiting = False, os.path.basename(file)[28:-6], None, None, None, None, None
        # Tokens are told by turn, so all answers of a turn share the list of its calls. Only cli and vscode have an owner who types.
        talked, attended, turn, asked, scripts = Talk(), False, None, [], []

        def begun(name, begin):
            if name not in calls:
                calls[name] = begin
                # A script shares its part with its commands.
                asked.extend([name] if begin.outer is None else [])
            talked.calls.append((name, begin.work.kind, begin.work.target))

        def take(record, line):
            nonlocal head, session, parent, origin, folder, before, waiting, attended, turn, asked, scripts
            data, at = record["payload"], datetime.fromisoformat(record["timestamp"]).astimezone()
            kind = data.get("type") if record["type"] in ("response_item", "event_msg") else record["type"]
            project = project_of(folder)
            if kind in ("turn_context", "task_started") and data.get("turn_id") != turn:
                turn, asked, scripts = data.get("turn_id"), [], []
            if kind == "session_meta" and not head:
                folder, attended = data.get("cwd"), data.get("source") in ("cli", "vscode")
                project = project_of(folder)
                head, session, parent, origin = True, data["id"], data.get("parent_thread_id"), data.get("forked_from_id")
            elif kind == "turn_context":
                project = project_of(data.get("cwd") or folder)
                folder = data.get("cwd") or folder
            elif kind in ("function_call", "custom_tool_call"):
                name, tool = data["call_id"], tool_name(data["name"])
                begun(name, Begin(session, project, tool, at, file, line, work(tool, None, folder)))
                scripts += [(at, name)] if tool == "exec" else []
            elif kind in ("function_call_output", "custom_tool_call_output"):
                words, name = text(record), data["call_id"]
                how = "failed" if name in calls and calls[name].tool == "exec" and words.startswith("Script failed") else "unmarked"
                results.setdefault(name, End(at, how, None, file, line, *look(words, how)))
            elif kind == "item_completed" and data["item"]["type"] == "CommandExecution":
                item, (start, end) = data["item"], (datetime.fromtimestamp(data[name] / 1000).astimezone() for name in ("started_at_ms", "completed_at_ms"))
                how = STATUS.get(item["status"], "unmarked")
                # No record names the script that ran a command. It is the last one that began before it.
                script = next((name for when, name in reversed(scripts) if when <= start), None)
                ended = End(end, how, refuser(item) if how == "refused" else None, file, line, *look(text(record), how))
                begun(item["id"], Begin(session, project, "command", start, file, line, work("command", {"command": command_of(item)}, item.get("cwd") or folder), script))
                results.setdefault(item["id"], ended)
            elif attended and (kind == "turn_aborted" or kind == "item_completed" and data["item"]["type"] == "UserMessage"):
                stopped, name = kind == "turn_aborted", data.get("turn_id") if kind == "turn_aborted" else data["item"].get("id")
                about = talked.stop() if stopped else talked.says(text(record), lambda name: name in results and results[name].outcome == "refused")
                # A fork repeats what was said before it.
                if about and (name is None or (kind, name) not in heard):
                    said.append(("stopped" if stopped else "corrected", about, session, file, line, at))
                heard.add((kind, name))
            elif kind == "token_count" and data.get("info"):
                total, last = tokens(data["info"]["total_token_usage"]), data["info"].get("last_token_usage")
                use = tokens(last) if last else tuple(new - old for new, old in zip(total, before or (0, 0, 0, 0)))
                # The same total told again is no new answer. A fork can repeat the totals of its origin.
                if total != before and total not in totals.get(origin, ()):
                    answers.append(Answer("codex", project, at, use, asked))
                totals.setdefault(session, set()).add(total)
                before = total
                if waiting and waiting[1].tokens == use:
                    waiting = None
            elif kind == "token_usage_record":
                waiting = data["response_id"], Answer("codex", project, at, tokens(data["usage"]))
            elif kind == "compacted" and waiting and waiting[0] == data.get("compaction_response_id") and waiting[0] not in compactions:
                # A compaction on the server has no token_count, only this record of its use.
                compactions.add(waiting[0])
                answers.append(waiting[1])
            see(sessions, "codex", session, parent, project, file, at)

        read_lines(home, file, notes, take)

    read_names = set()
    for file in files(home, [".codex/sessions/**/*.jsonl", ".codex/archived_sessions/**/*.jsonl"], since, notes):
        # The same file can be in both folders.
        if os.path.basename(file) not in read_names:
            read_names.add(os.path.basename(file))
            read_file(file)
    calls, said = join("codex", sessions, calls, results, said)
    return list(sessions.values()), calls, [answer for answer in answers if any(answer.tokens)], said


def command_of(item):
    run = item.get("command")
    if isinstance(run, str) or not run:
        return run
    # Codex wraps a command in a shell of its own.
    return run[2] if len(run) == 3 and re.fullmatch(r"-[a-z]*c", run[1]) else shlex.join(run)


def text(record, key=None, signal=None):
    """The text behind a pointer: the output of the call, the message, or the command that waited. Start and end of a command are one record."""
    data = record["payload"]
    item = data.get("item") or data
    if signal == "waiting":
        return command_of(item) or item.get("arguments") or item.get("input") or ""
    found = next((item[name] for name in ("content", "aggregated_output", "output", "reason") if item.get(name)), "")
    return found if isinstance(found, str) else "\n".join(part["text"] for part in found if isinstance(part.get("text"), str))


def refuser(item):
    text = " ".join(item.get(name) or "" for name in ("aggregated_output", "stderr", "stdout"))
    return "owner" if "rejected by user" in text else "classifier" if "automatic approval review" in text else "rule"


def tokens(usage):
    read, write = usage.get("cached_input_tokens") or 0, usage.get("cache_write_input_tokens") or 0
    # The input holds both parts of the cache.
    return max(0, usage["input_tokens"] - read - write), usage["output_tokens"], write, read
