"""Copilot: ~/.copilot/session-state/<session>/events.jsonl. Subagents write into the file of their parent, with their agentId."""
import os
from datetime import datetime

from friction.read import Answer, Call, files, join, project_of, read_lines, see, tool_name

REFUSED = {"denied-interactively-by-user": "owner", "denied-no-approval-rule-and-could-not-request-from-user": "nobody"}


def read(home, since, notes):
    """Sessions, calls and answers of the files changed since then. What can't be read goes to notes."""
    sessions, calls, results, answers, refused, seen = {}, {}, {}, [], [], set()

    def read_file(file):
        main, project, before, closings, measured = file.split(os.sep)[2], None, (0, 0, 0, 0), [], False

        def take(record, line):
            nonlocal project, before, measured
            kind, data, copy = record["type"], record["data"], record.get("id") in seen
            at, session, key = datetime.fromisoformat(record["timestamp"]).astimezone(), record.get("agentId") or main, (file, data.get("toolCallId"))
            hash(key)  # a strange id fails here, before anything is counted
            if kind in ("session.start", "session.resume", "session.context_changed"):
                project = project_of((data.get("context") or data).get("cwd")) or project
            elif kind == "session.usage_record":
                use, measured = tokens(data["usage"]), True
            elif kind == "session.shutdown":
                models = [tokens(model["usage"]) for model in (data.get("modelMetrics") or {}).values()]
                total = tuple(map(sum, zip((0, 0, 0, 0), *models)))
                use, before = tuple(max(0, new - old) for new, old in zip(total, before)), total
            elif kind == "tool.execution_start":
                call = session, project, tool_name(data["toolName"]), at, file, line
            elif kind == "tool.execution_complete":
                bad = data.get("success") is False or (data.get("shellExecution") or {}).get("exitCode")
            elif kind == "permission.completed":
                answered = data["result"]["kind"]

            see(sessions, "copilot", session, main if session != main else None, project, file, at)
            if copy:
                return
            seen.add(record.get("id"))
            if kind == "session.usage_record":
                answers.append(Answer("copilot", project, at, use))
            elif kind == "session.shutdown":
                closings.append(Answer("copilot", project, at, use))
            elif kind == "tool.execution_start":
                calls.setdefault(key, call)
            elif kind == "tool.execution_complete":
                results.setdefault(key, (at, "failed" if bad else "ok", None, file, line))
            elif kind == "subagent.started" and key in calls:
                # The call that started it can be one of another subagent.
                sessions[session] = sessions[session]._replace(parent=calls[key][0])
            elif kind == "permission.completed" and answered.startswith("denied"):
                refused.append(Call("copilot", session, project, None, at, at, "refused", REFUSED.get(answered, "rule"), file, line, file, line))

        read_lines(home, file, notes, take)
        # A closing holds the tokens of all answers so far, on its own day. It counts only when the answers are not there.
        if not measured:
            answers.extend(closings)

    for file in files(home, [".copilot/session-state/*/events.jsonl"], since, notes):
        read_file(file)
    return list(sessions.values()), join("copilot", calls, results) + refused, [answer for answer in answers if any(answer.tokens)]


def tokens(usage):
    read, write = usage.get("cacheReadTokens") or 0, usage.get("cacheWriteTokens") or 0
    # The input holds both parts of the cache.
    return max(0, (usage.get("inputTokens") or 0) - read - write), usage.get("outputTokens") or 0, write, read
