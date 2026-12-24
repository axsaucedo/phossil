"""Codex: ~/.codex/sessions/<year>/<month>/<day>/rollout-<time>-<session>.jsonl, and archived_sessions/."""
import os
from datetime import datetime

from friction.read import Answer, files, join, project_of, read_lines, see, tool_name

STATUS = {"completed": "ok", "failed": "failed", "declined": "refused"}


def read(home, since, notes):
    """Sessions, calls and answers of the files changed since then. What can't be read goes to notes."""
    sessions, calls, results, answers, totals, compactions = {}, {}, {}, [], {}, set()

    def read_file(file):
        # The first head of a file is its own. A second one is the parent's.
        head, session, parent, origin, project, before, waiting = False, os.path.basename(file)[28:-6], None, None, None, None, None

        def take(record, line):
            nonlocal head, session, parent, origin, project, before, waiting
            data, at = record["payload"], datetime.fromisoformat(record["timestamp"]).astimezone()
            kind = data.get("type") if record["type"] in ("response_item", "event_msg") else record["type"]
            if kind == "session_meta" and not head:
                project = project_of(data.get("cwd"))
                head, session, parent, origin = True, data["id"], data.get("parent_thread_id"), data.get("forked_from_id")
            elif kind == "turn_context":
                project = project_of(data.get("cwd")) or project
            elif kind in ("function_call", "custom_tool_call"):
                calls.setdefault(data["call_id"], (session, project, tool_name(data["name"]), at, file, line))
            elif kind in ("function_call_output", "custom_tool_call_output"):
                failed = calls.get(data["call_id"], (None,) * 3)[2] == "exec" and first_text(data["output"]).startswith("Script failed")
                results.setdefault(data["call_id"], (at, "failed" if failed else "unmarked", None, file, line))
            elif kind == "item_completed" and data["item"]["type"] == "CommandExecution":
                item, (start, end) = data["item"], (datetime.fromtimestamp(data[name] / 1000).astimezone() for name in ("started_at_ms", "completed_at_ms"))
                how = STATUS.get(item["status"], "unmarked")
                calls.setdefault(item["id"], (session, project, "command", start, file, line))
                results.setdefault(item["id"], (end, how, refuser(item) if how == "refused" else None, file, line))
            elif kind == "token_count" and data.get("info"):
                total, last = tokens(data["info"]["total_token_usage"]), data["info"].get("last_token_usage")
                use = tokens(last) if last else tuple(new - old for new, old in zip(total, before or (0, 0, 0, 0)))
                # The same total told again is no new answer. A fork can repeat the totals of its origin.
                if total != before and total not in totals.get(origin, ()):
                    answers.append(Answer("codex", project, at, use))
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
    return list(sessions.values()), join("codex", calls, results), [answer for answer in answers if any(answer.tokens)]


def first_text(output):
    return output if isinstance(output, str) else next((part["text"] for part in output if "text" in part), "")


def refuser(item):
    text = " ".join(item.get(name) or "" for name in ("aggregated_output", "stderr", "stdout"))
    return "owner" if "rejected by user" in text else "classifier" if "automatic approval review" in text else "rule"


def tokens(usage):
    read, write = usage.get("cached_input_tokens") or 0, usage.get("cache_write_input_tokens") or 0
    # The input holds both parts of the cache.
    return max(0, usage["input_tokens"] - read - write), usage["output_tokens"], write, read
