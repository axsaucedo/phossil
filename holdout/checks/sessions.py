"""Made-up session files of the three agents, in the shapes the format notes describe. Nothing here is a real session."""
import datetime
import itertools
import json
import os
import uuid

number = itertools.count(1)
SHELL = {"claude": "Bash", "copilot": "bash", "codex": "command"}
FOLDER = {"claude": ".claude", "copilot": ".copilot", "codex": ".codex"}


def new_id(prefix=""):
    # Spread over the whole id, so that two ids never share their first characters.
    return prefix + str(uuid.uuid5(uuid.NAMESPACE_OID, "holdout-%d" % next(number)))


def stamp(when):
    return when.strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % (when.microsecond // 1000)


def ms(when):
    return int(when.timestamp() * 1000)


class Session:
    """One session file. Time moves on with each call; use at() to start calls side by side."""

    def __init__(self, home, agent, cwd="/work/shop", at="2026-11-16T09:00:00", parent=None, launched_by=None, source="cli", entrypoint="cli"):
        self.home, self.agent, self.cwd, self.parent, self.entrypoint = home, agent, cwd, parent, entrypoint
        self.at(at)
        self.rows, self.id, self.turn = [], new_id(), new_id()
        self.agent_id = None
        if agent == "claude":
            self.path = ".claude/projects/%s/%s.jsonl" % (cwd.replace("/", "-").replace(".", "-"), self.id)
            if parent:
                self.agent_id = self.id.replace("-", "")[:17]
                self.path = "%s/subagents/agent-%s.jsonl" % (parent.path[:-6], self.agent_id)
                home.write(self.path[:-6] + ".meta.json", [{"agentType": "general-purpose", "toolUseId": launched_by}])
        elif agent == "copilot":
            self.path = ".copilot/session-state/%s/events.jsonl" % self.id
            if parent:
                # A Copilot subagent writes into the file of its parent.
                self.path, self.rows, self.agent_id = parent.path, parent.rows, self.id
                self.event("subagent.started", toolCallId=launched_by, agentName="explore", executionMode="sync")
            else:
                self.event("session.start", sessionId=self.id, copilotVersion="1.0.60", context={"cwd": cwd, "gitRoot": cwd})
        else:
            self.path = ".codex/sessions/2026/11/16/rollout-2026-11-16T10-00-00-%s.jsonl" % self.id
            meta = {"id": self.id, "cwd": cwd, "source": source, "cli_version": "0.150.0", "history_mode": "paginated"}
            if parent:
                meta["parent_thread_id"], meta["source"] = parent.id, {"subagent": {"thread_spawn": {"parent_thread_id": parent.id}}}
            self.codex("session_meta", meta)
            if parent:
                self.codex("session_meta", {"id": parent.id, "cwd": parent.cwd, "source": "cli", "cli_version": "0.150.0"})
            self.new_turn()
        home.sessions.append(self)

    def at(self, when):
        if isinstance(when, str):
            when = datetime.datetime.fromisoformat(when).replace(tzinfo=datetime.timezone.utc)
        self.now = when

    def pass_time(self, seconds):
        self.now += datetime.timedelta(seconds=seconds)

    # The record shapes.

    def claude(self, kind, when=None, **fields):
        row = {"parentUuid": new_id(), "isSidechain": bool(self.parent), "userType": "external", "cwd": self.cwd,
               "sessionId": self.parent.id if self.parent else self.id, "version": "2.1.280", "gitBranch": "main", "entrypoint": self.entrypoint,
               "type": kind, "uuid": new_id(), "timestamp": stamp(when or self.now), **fields}
        if self.agent_id:
            row["agentId"] = self.agent_id
        self.rows.append(row)
        return row

    def event(self, kind, when=None, **data):
        row = {"id": new_id(), "parentId": new_id(), "timestamp": stamp(when or self.now), "type": kind, "data": data}
        if self.agent_id:
            row["agentId"] = self.agent_id
        self.rows.append(row)
        return row

    def codex(self, kind, payload, when=None):
        row = {"timestamp": stamp(when or self.now), "ordinal": len(self.rows), "type": kind, "payload": payload}
        self.rows.append(row)
        return row

    def new_turn(self):
        self.turn = new_id()
        if self.agent == "codex":
            self.codex("event_msg", {"type": "task_started", "turn_id": self.turn})
            self.codex("turn_context", {"turn_id": self.turn, "cwd": self.cwd, "approval_policy": "on-request"})

    # What people and agents do.

    def say(self, text, **fields):
        """A message typed by the owner, unless the fields say otherwise."""
        self.pass_time(5)
        if self.agent == "claude":
            self.claude("user", **{"origin": {"kind": "human"}, "message": {"role": "user", "content": text}, **fields})
        elif self.agent == "copilot":
            self.event("user.message", content=text, **fields)
        else:
            self.new_turn()
            self.codex("event_msg", {"type": "item_completed", "turn_id": self.turn,
                                     "item": {"type": "UserMessage", "id": new_id(), "content": [{"type": "text", "text": text}]}})
        self.pass_time(5)

    def queue(self, text):
        self.claude("attachment", attachment={"type": "queued_command", "prompt": text, "commandMode": "prompt", "origin": {"kind": "human"}})

    def stop(self):
        self.pass_time(1)
        if self.agent == "claude":
            self.claude("user", message={"role": "user", "content": [{"type": "text", "text": "[Request interrupted by user]"}]})
        elif self.agent == "copilot":
            self.event("abort", reason="user_initiated")
        else:
            self.codex("event_msg", {"type": "turn_aborted", "turn_id": self.turn, "reason": "interrupted"})

    def run(self, command, how="ok", output="done", seconds=2, **more):
        """A shell command. In Codex the model calls a script, and the command is an item of its own."""
        if self.agent != "codex":
            fields = {"command": command, "description": "run it", **more.pop("fields", {})}
            return self.call(SHELL[self.agent], fields, how, output, seconds, **more)
        script, item, begin = new_id("call_"), new_id("exec-"), self.now
        end = begin + datetime.timedelta(seconds=seconds)
        self.codex("response_item", {"type": "custom_tool_call", "status": "completed", "call_id": script, "name": "exec",
                                     "input": "await tools.exec_command({cmd: %s})" % json.dumps(command)})
        status, code = {"ok": ("completed", 0), "failed": ("failed", 1)}.get(how, ("declined", -1))
        self.codex("event_msg", {"type": "item_completed", "turn_id": self.turn, "started_at_ms": ms(begin), "completed_at_ms": ms(end),
                                 "item": {"type": "CommandExecution", "id": item, "command": ["/bin/zsh", "-lc", command], "cwd": self.cwd,
                                          "status": status, "exit_code": code, "aggregated_output": output,
                                          "duration": {"secs": seconds, "nanos": 0}}}, end)
        self.codex("response_item", {"type": "custom_tool_call_output", "call_id": script,
                                     "output": [{"type": "input_text", "text": "Script completed\nWall time 1 seconds"}]}, end)
        self.now = end
        self.pass_time(1)
        return item

    def call(self, tool, fields, how="ok", output="done", seconds=2, use=None, answer=None, denial=None, flag=False):
        """One call and its result. how: ok, failed, open (no result), or for Claude Code flagged, with a denial kind or none."""
        begin, end = self.now, self.now + datetime.timedelta(seconds=seconds)
        name = new_id({"claude": "toolu_", "copilot": "tooluse_", "codex": "call_"}[self.agent])
        if self.agent == "claude":
            self.claude("assistant", **self.said([{"type": "tool_use", "id": name, "name": tool, "input": fields}], use, answer))
            if how != "open":
                result = {"tool_use_id": name, "type": "tool_result", "content": output}
                if how != "ok":
                    result["is_error"] = True
                more = {"toolDenialKind": denial} if denial else {}
                self.claude("user", end, message={"role": "user", "content": [result]}, **more)
        elif self.agent == "copilot":
            self.event("tool.execution_start", toolCallId=name, toolName=tool, arguments=fields)
            if how != "open":
                # A command that ends badly still says success. Only its exit code tells.
                by_code = how == "failed" and tool == "bash" and not flag
                data = {"toolCallId": name, "success": how != "failed" or by_code}
                if data["success"]:
                    data["result"] = {"content": output}
                    if tool == "bash":
                        data["shellExecution"] = {"exitCode": int(by_code)}
                else:
                    data["error"] = {"message": output, "code": "failure"}
                self.event("tool.execution_complete", end, **data)
        else:
            self.codex("response_item", {"type": "function_call", "status": "completed", "call_id": name, "name": tool, "arguments": json.dumps(fields)})
            if how != "open":
                self.codex("response_item", {"type": "function_call_output", "call_id": name, "output": output}, end)
        self.now = end
        self.pass_time(1)
        return name

    def said(self, content, use=None, answer=None):
        """The fields of one record of an answer. Records of one answer share its ids."""
        name = answer or new_id()
        use = use or (3, 20, 0, 100)
        return {"requestId": "req_" + name, "message": {
            "id": "msg_" + name, "type": "message", "role": "assistant", "model": "claude-opus-4-5", "content": content,
            "usage": {"input_tokens": use[0], "output_tokens": use[1], "cache_creation_input_tokens": use[2], "cache_read_input_tokens": use[3]}}}

    def count_tokens(self, last, total):
        """Codex: the running total after an answer."""
        def usage(row):
            # The input holds what came from the cache.
            return {"input_tokens": row[0] + row[3], "cached_input_tokens": row[3], "output_tokens": row[1],
                    "reasoning_output_tokens": 0, "total_tokens": sum(row)}
        self.codex("token_usage_record", {"turn_id": self.turn, "response_id": new_id("resp_"), "thread_id": self.id, "usage": usage(last)})
        self.codex("event_msg", {"type": "token_count", "info": {"total_token_usage": usage(total), "last_token_usage": usage(last)}})

    def usage_record(self, use):
        self.event("session.usage_record", usage=copilot_usage(use))

    def close(self, use):
        """Copilot: a closing. Its totals run on when the session is opened again."""
        self.event("session.shutdown", shutdownType="routine",
                   modelMetrics={"gpt-5.1": {"requests": {"count": 1, "cost": 0}, "usage": copilot_usage(use)}})


def copilot_usage(use):
    return {"model": "gpt-5.1", "inputTokens": use[0] + use[2] + use[3], "outputTokens": use[1], "cacheWriteTokens": use[2],
            "cacheReadTokens": use[3], "reasoningTokens": 0}


class Home:
    """A made-up home folder with the three agent folders in it."""

    def __init__(self, folder):
        self.folder, self.sessions = folder, []

    def session(self, agent, *args, **more):
        return Session(self, agent, *args, **more)

    def write(self, path, rows, last_newline=True):
        path = os.path.join(self.folder, path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        # Text goes in as it is, so that odd characters reach the reader raw. No spaces: ccusage skips Claude Code lines that have them.
        text = "\n".join(row if isinstance(row, str) else json.dumps(row, ensure_ascii=False, separators=(",", ":")) for row in rows)
        with open(path, "w", encoding="utf-8", newline="") as out:
            out.write(text + ("\n" if last_newline else ""))
        times = [row["timestamp"] for row in rows if isinstance(row, dict) and row.get("timestamp")]
        if times:
            last = datetime.datetime.fromisoformat(max(times).replace("Z", "+00:00")).timestamp()
            os.utime(path, (last, last))

    def save(self, last_newline=True):
        for session in self.sessions:
            self.write(session.path, session.rows, last_newline)

    def line(self, path, number):
        with open(os.path.join(self.folder, path), encoding="utf-8", newline="\n") as lines:
            return next(itertools.islice(lines, number - 1, None), "")

    def records(self, folder=""):
        """Every record that can be read, straight from the files."""
        for where, _, names in os.walk(os.path.join(self.folder, folder)):
            for name in sorted(names):
                if name.endswith(".jsonl"):
                    with open(os.path.join(where, name), encoding="utf-8", newline="\n") as lines:
                        for line in lines:
                            try:
                                row = json.loads(line)
                            except ValueError:
                                continue
                            if isinstance(row, dict):
                                yield row
