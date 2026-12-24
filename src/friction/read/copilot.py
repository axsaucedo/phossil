"""Copilot: ~/.copilot/session-state/<session>/events.jsonl. Subagents write into the file of their parent, with their agentId."""
import json
import os
from datetime import datetime

from friction.read import Answer, Begin, Call, End, files, join, read_lines, see, tool_name
from friction.rules import Talk, look, project_of, work

REFUSED = {"denied-interactively-by-user": "owner", "denied-no-approval-rule-and-could-not-request-from-user": "nobody"}


def read(home, since, notes):
    """Sessions, calls, answers, and stops and corrections, of the files changed since then. What can't be read goes to notes."""
    sessions, calls, results, answers, refused, said, seen = {}, {}, {}, [], [], [], {}

    def read_file(file):
        main, folder, project, before, closings, measured = file.split(os.sep)[2], None, None, (0, 0, 0, 0), [], False
        talked, turns = Talk(), {}  # of each agent: the calls of its answer, and whether the use of that answer was told

        def take(record, line):
            nonlocal folder, project, before, measured
            kind, data, copy = record["type"], record["data"], record.get("id") in seen
            at, session, key = datetime.fromisoformat(record["timestamp"]).astimezone(), record.get("agentId") or main, (file, data.get("toolCallId"))
            hash(key)  # a strange id fails here, before anything is counted
            begin = about = None
            if kind in ("session.start", "session.resume", "session.context_changed"):
                folder = (data.get("context") or data).get("cwd") or folder
                project = project_of(folder) or project
            elif kind == "session.usage_record":
                use, measured = tokens(data["usage"]), True
            elif kind == "session.shutdown":
                models = [tokens(model["usage"]) for model in (data.get("modelMetrics") or {}).values()]
                total = tuple(map(sum, zip((0, 0, 0, 0), *models)))
                use, before = tuple(max(0, new - old) for new, old in zip(total, before)), total
            elif kind == "tool.execution_start":
                tool, given = tool_name(data["toolName"]), data.get("arguments")
                behind = isinstance(given, dict) and (given.get("mode") in ("async", "background") or given.get("detach") is True)
                begin = Begin(session, project, tool, at, file, line, work(tool, given, folder, behind))
            elif kind == "tool.execution_complete":
                how = "failed" if data.get("success") is False or (data.get("shellExecution") or {}).get("exitCode") else "ok"
                end = End(at, how, None, file, line, *look(text(record), how))
            elif kind == "permission.completed":
                answered = data["result"]["kind"]

            see(sessions, "copilot", session, main if session != main else None, project, file, at)
            if session == main:
                # A copied part is history too: the owner can speak about its calls. They have the key of the origin.
                if begin:
                    talked.calls.append((seen.get(record.get("id"), key), begin.work.kind, begin.work.target))
                elif kind == "abort":
                    about = talked.stop()
                elif kind == "user.message" and not data.get("source"):
                    about = talked.says(text(record), lambda key: False)
            if copy:
                return
            seen[record.get("id")] = key
            if about:
                said.append(("stopped" if kind == "abort" else "corrected", about, session, file, line, at))
            turn = turns.setdefault(session, [[], False])
            if kind in ("assistant.turn_start", "assistant.turn_end") or kind == "session.usage_record" and turn[1]:
                turn = turns[session] = [[], False]
            if kind == "session.usage_record":
                answers.append(Answer("copilot", project, at, use, turn[0]))
                turn[1] = True
            elif kind == "session.shutdown":
                closings.append(Answer("copilot", project, at, use))
            elif kind == "tool.execution_start":
                turn[0] += [key] if key not in calls else []
                calls.setdefault(key, begin)
            elif kind == "tool.execution_complete":
                results.setdefault(key, end)
            elif kind == "subagent.started" and key in calls:
                # The call that started it can be one of another subagent.
                sessions[session] = sessions[session]._replace(parent=calls[key].session)
            elif kind == "permission.completed" and answered.startswith("denied"):
                refused.append(Call("copilot", session, project, None, at, at, "refused", REFUSED.get(answered, "rule"), file, line, file, line))

        read_lines(home, file, notes, take)
        # A closing holds the tokens of all answers so far, on its own day. It counts only when the answers are not there.
        if not measured:
            answers.extend(closings)

    for file in files(home, [".copilot/session-state/*/events.jsonl"], since, notes):
        read_file(file)
    calls, said = join("copilot", sessions, calls, results, said)
    return list(sessions.values()), calls + refused, [answer for answer in answers if any(answer.tokens)], said


def text(record, key=None, signal=None):
    """The text behind a pointer: the command, the output of the call, or the message."""
    data = record["data"]
    if record["type"] == "tool.execution_start":
        given = data.get("arguments")
        return isinstance(given, dict) and given.get("command") or json.dumps(given, ensure_ascii=False)
    found = (data.get("result") or data.get("error") or {}) if record["type"] == "tool.execution_complete" else data
    words = found if isinstance(found, str) else found.get("content") or found.get("message") or found.get("reason")
    return words if isinstance(words, str) else ""


def tokens(usage):
    read, write = usage.get("cacheReadTokens") or 0, usage.get("cacheWriteTokens") or 0
    # The input holds both parts of the cache.
    return max(0, (usage.get("inputTokens") or 0) - read - write), usage.get("outputTokens") or 0, write, read
