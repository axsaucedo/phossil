"""Made-up session files with a known answer, counted by ccusage. Shows where it is right and wrong.

A row is [input, output, cache write, cache read]. "want" is what was really used, by day.
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(subprocess.check_output(
    ["git", "-C", os.path.dirname(os.path.abspath(__file__)), "rev-parse", "--show-toplevel"], text=True).strip())
KEYS = ("inputTokens", "outputTokens", "cacheCreationTokens", "cacheReadTokens")
D1, D2 = "2026-01-10", "2026-01-11"
NOON = D1 + "T12:00:00.000Z"


def claude(message="msg_1", request="req_1", use=(10, 100, 1000, 10000), at=NOON, session="s1", model="claude-opus-4-5",
           side=False, content=(), split=None):
    usage = dict(input_tokens=use[0], output_tokens=use[1], cache_creation_input_tokens=use[2], cache_read_input_tokens=use[3])
    if split is not None:
        usage["cache_creation"] = {"ephemeral_5m_input_tokens": split, "ephemeral_1h_input_tokens": 0}
    row = dict(type="assistant", timestamp=at, sessionId=session, version="2.1.0", isSidechain=side,
               message=dict(id=message, role="assistant", model=model, content=list(content), usage=usage))
    if request:
        row["requestId"] = request
    return row


def codex_meta(name, parent=None, at=NOON):
    return dict(type="session_meta", timestamp=at, payload=dict(id=name, **({"forked_from_id": parent} if parent else {})))


def codex(last, total, at=NOON):
    def use(row):
        # In Codex the input includes what came from the cache.
        return dict(input_tokens=row[0] + row[3], cached_input_tokens=row[3], output_tokens=row[1],
                    reasoning_output_tokens=0, total_tokens=sum(row))
    info = dict(total_token_usage=use(total))
    if last:
        info["last_token_usage"] = use(last)
    return dict(type="event_msg", timestamp=at, payload=dict(type="token_count", info=info))


def copilot(use, at=NOON, event="e1", calls=1, model="gpt-5.1"):
    usage = dict(inputTokens=use[0] + use[2] + use[3], outputTokens=use[1], cacheWriteTokens=use[2], cacheReadTokens=use[3], reasoningTokens=0)
    return dict(type="session.shutdown", id=event, timestamp=at,
                data=dict(modelMetrics={model: dict(requests=dict(count=calls, cost=0), usage=usage)}))


def telemetry(use, answered_by):
    facts = {"gen_ai.operation.name": "chat", "gen_ai.conversation.id": "s1", "gen_ai.request.model": "claude-opus-4.6",
             "gen_ai.response.model": answered_by, "gen_ai.usage.input_tokens": use[0] + use[2] + use[3], "gen_ai.usage.output_tokens": use[1],
             "gen_ai.usage.cache_creation.input_tokens": use[2], "gen_ai.usage.cache_read.input_tokens": use[3]}
    return dict(type="span", name="chat", traceId="t1", spanId="p1", endTime=[1768046399, 0], attributes=facts)  # one second before noon


def copilot_answer(output, at=NOON):
    return dict(type="assistant.message", id="a", timestamp=at, data=dict(messageId="m", content="", outputTokens=output))


ONE = [10, 100, 1000, 10000]
C = [10, 100, 0, 1000]
C2 = [20, 200, 0, 2000]
P = "projects/p/"
R = "sessions/2026/01/10/rollout-2026-01-10T12-00-00-"
S = "session-state/s1/events.jsonl"
later = D1 + "T12:00:09.000Z"
CASES = [
    ("claude", "answer in three equal records", {P + "s1.jsonl": [claude()] * 3}, {D1: ONE}),
    ("claude", "output grows, last is largest", {P + "s1.jsonl": [claude(use=(10, 1, 1000, 10000)), claude()]}, {D1: ONE}),
    ("claude", "last record is smaller than the first", {P + "s1.jsonl": [claude(use=(10, 200, 1000, 10000)), claude()]}, {D1: ONE}),
    ("claude", "equal records over midnight count on the first day", {P + "s1.jsonl": [claude(at=D1 + "T22:59:59.000Z"), claude(at=D1 + "T23:00:01.000Z")]}, {D1: ONE}),
    ("claude", "growing record over midnight counts on the later day", {P + "s1.jsonl": [claude(at=D1 + "T22:59:59.000Z", use=(10, 1, 1000, 10000)), claude(at=D1 + "T23:00:01.000Z")]}, {D2: ONE}),
    ("claude", "synthetic answer with tokens is in the totals", {P + "s1.jsonl": [claude(), claude("msg_2", "req_2", (1, 1, 0, 0), model="<synthetic>")]}, {D1: [11, 101, 1000, 10000]}),
    ("claude", "subagent and workflow files are read", {P + "s1.jsonl": [claude()], P + "s1/subagents/agent-a.jsonl": [claude("msg_2", "req_2", side=True)], P + "s1/subagents/workflows/w/agent-b.jsonl": [claude("msg_3", "req_3", side=True)]}, {D1: [30, 300, 3000, 30000]}),
    ("claude", "resumed session copies the answer", {P + "s1.jsonl": [claude()], P + "s2.jsonl": [claude(session="s2")]}, {D1: ONE}),
    ("claude", "same copy without a request id", {P + "s1.jsonl": [claude(request=None)], P + "s2.jsonl": [claude(request=None, session="s2")]}, {D1: ONE}),
    ("claude", "tool input holds a null named model", {P + "s1.jsonl": [claude(content=[dict(type="tool_use", id="t", name="Agent", input=dict(model=None))])]}, {D1: ONE}),
    ("claude", "cache split is zero but the total is not", {P + "s1.jsonl": [claude(split=0)]}, {D1: ONE}),
    ("claude", "old file time with --since", {P + "s1.jsonl": [claude()], "old": P + "s1.jsonl"}, {D1: ONE}),
    ("codex", "two answers", {R + "a.jsonl": [codex_meta("a"), codex(C, C), codex(C, C2, later)]}, {D1: C2}),
    ("codex", "count repeated with the same total", {R + "a.jsonl": [codex_meta("a"), codex(C, C), codex(C, C, later)]}, {D1: C}),
    ("codex", "only running totals", {R + "a.jsonl": [codex_meta("a"), codex(None, C), codex(None, C2, later)]}, {D1: C2}),
    ("codex", "answers either side of midnight", {R + "a.jsonl": [codex_meta("a"), codex(C, C, D1 + "T22:59:59.000Z"), codex(C, C2, D1 + "T23:00:01.000Z")]}, {D1: C, D2: C}),
    ("codex", "fork copies its parent", {R + "a.jsonl": [codex_meta("a"), codex(C, C)], R + "b.jsonl": [codex_meta("b", "a", later), codex(C, C, later), codex(C, C2, D1 + "T12:01:00.000Z")]}, {D1: C2}),
    ("codex", "fork of a missing parent, one copied answer", {R + "b.jsonl": [codex_meta("b", "a", later), codex(C, C, later), codex(C, C2, D1 + "T12:01:00.000Z")]}, {D1: C}),
    ("codex", "same file archived", {R + "a.jsonl": [codex_meta("a"), codex(C, C)], "archived_sessions/rollout-2026-01-10T12-00-00-a.jsonl": [codex_meta("a"), codex(C, C)]}, {D1: C}),
    ("copilot", "closed session", {S: [copilot(ONE)]}, {D1: ONE}),
    ("copilot", "resumed, totals run on", {S: [copilot(ONE), copilot([2 * n for n in ONE], later, "e2", 2)]}, {D1: [2 * n for n in ONE]}),
    ("copilot", "resumed, totals start again", {S: [copilot(ONE), copilot(ONE, later, "e2")]}, {D1: [2 * n for n in ONE]}),
    ("copilot", "telemetry of the same call, same model name", {S: [copilot(ONE, model="claude-opus-4.6")], "otel/a.jsonl": [telemetry(ONE, "claude-opus-4.6")]}, {D1: ONE}),
    ("copilot", "telemetry of the same call, model written 4-6 and not 4.6", {S: [copilot(ONE, model="claude-opus-4.6")], "otel/a.jsonl": [telemetry(ONE, "claude-opus-4-6")]}, {D1: ONE}),
    ("copilot", "never closed", {S: [copilot_answer(100)]}, {D1: [0, 100, 0, 0]}),
    ("copilot", "work on day one, closed on day two", {S: [copilot_answer(100), copilot(ONE, D2 + "T12:00:00.000Z")]}, {D1: ONE}),
]


def run(agent, files, extra=()):
    folder = pathlib.Path(tempfile.mkdtemp(dir=ROOT / "tmp"))
    try:
        for name, rows in files.items():
            if name == "old":
                os.utime(folder / rows, (0, 0))
                extra = ("--since", "20260110")
                continue
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows))
        # The home folder is made up too, so no real session can be read by mistake.
        env = dict(PATH=os.environ["PATH"], HOME=str(folder), TZ="Europe/Berlin", CLAUDE_CONFIG_DIR=str(folder),
                   CODEX_HOME=str(folder), COPILOT_HOME=str(folder), LOG_LEVEL="0")
        out = subprocess.run(["ccusage", agent, "daily", "--json", "--offline", *extra], env=env, cwd=folder,
                             capture_output=True, text=True, check=True).stdout
        return json.loads(out)
    finally:
        shutil.rmtree(folder)


def table(report):
    return {day["date"]: [day[key] for key in KEYS] for day in report["daily"]}


if __name__ == "__main__":
    if sys.argv[1:] == ["raw"]:
        for agent in ("claude", "codex", "copilot"):
            print(json.dumps(run(agent, next(c[2] for c in CASES if c[0] == agent))))
        sys.exit()
    for agent, name, files, want in CASES:
        got = table(run(agent, files))
        print("right" if got == want else "WRONG", agent, "-", name, "" if got == want else f"want {want} got {got}")
    # The same instant is the 11th in Berlin and the 10th in UTC.
    late = {P + "s1.jsonl": [claude(at=D1 + "T23:30:00.000Z")]}
    print("time zone: system", *table(run("claude", late)), "- with -z UTC", *table(run("claude", late, ("-z", "UTC"))))
