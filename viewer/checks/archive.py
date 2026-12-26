"""make_archive.py HOME SCALE [SEED] : a made-up home folder with sessions of three agents over 14 days.
SCALE 1 is a large archive: 237 sessions, 659 helpers, 132,000 calls, 5 GB. No real text in it."""
import datetime as dt, json, math, os, random, sys, uuid
home, scale = sys.argv[1], float(sys.argv[2]); R = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 5)
END = dt.datetime(2026, 12, 25, 17, 0)
PROJECTS = "mossgate tallyhook kilnlog lanternfish papertrail driftwood quillbox saltmarsh copperline fernery nightbus orrery pebblework tidepool windrow thistle".split()
PRIVATE = "acme-billing acme-search acme-portal".split()   # must stay out when only /work/own is allowed
PARTS = "the reminder mail,the import job,the price table,the search page,the backup script,the label printer,the settings page,the sync worker,the weekly report,the login form,the test setup,the release notes".split(",")
ASKS = ["make {p} faster, it takes ages since last week", "{p} shows the wrong date after midnight", "add a dry run to {p}", "why does {p} fail on the second try?", "clean up {p} but keep the behaviour", "write tests for {p} first, then fix the empty case", "{p}: say plainly what went wrong when the network is down", "can you look at {p} and tell me what you would drop"]
MORE = ["no, not like that. keep the old name", "good. now do the same for {p}", "still broken, same message", "ok, commit it", "wait, why did you touch {p}?", "yes, go on", "run all the tests, not only the new ones"]
SAY = ["I will look at how it works today first.", "The test fails for the reason we expected.", "That was the cause: the value is read twice.", "All tests pass. I also checked the empty case.", "I changed one line and left the rest alone."]
SYL = "ba ke li mo nu ra se ti vo za dri fle gra plo sku tro bel cor den fal gim hol jas kel lor mer nor pel quin ros".split()
WORDS = ["".join(R.choice(SYL) for _ in range(R.randint(2, 4))) for _ in range(40000)]
WEIGHT = [1 / (i + 3) for i in range(len(WORDS))]
def pool(n):
    w = R.choices(WORDS, WEIGHT, k=n); out = []
    for i in range(0, n, 9): out.append(f"{'  ' * R.randint(0, 3)}{' '.join(w[i:i+9])}")
    return "\n".join(out)
POOL = pool(1_500_000)
def text(mean):
    n = min(int(R.lognormvariate(math.log(mean) - 0.72, 1.2)), 400_000); a = R.randrange(len(POOL) - n - 1); return f"run {R.getrandbits(48):012x}\n" + POOL[a:a + n]
uid = lambda: str(uuid.UUID(int=R.getrandbits(128), version=4))
ms = lambda t: int(t.replace(tzinfo=dt.timezone.utc).timestamp() * 1000)
iso = lambda t: t.strftime("%Y-%m-%dT%H:%M:%S.") + f"{t.microsecond // 1000:03}Z"
fill = lambda s: s.replace("{p}", R.choice(PARTS))
def steps(calls, start, mean, helper=False):
    """One session as plain steps, for all three formats."""
    t = start; yield "user", t, fill(R.choice(ASKS)), None
    for i in range(calls):
        t += dt.timedelta(seconds=R.expovariate(1 / 9))
        if not helper and i and R.random() < 0.06:
            yield "say", t, R.choice(SAY), None
            t += dt.timedelta(seconds=R.expovariate(1 / 240)); yield "user", t, fill(R.choice(MORE)), None
        kind = R.choices(["Bash", "Read", "Edit", "Grep"], [50, 25, 15, 10])[0]
        path = f"src/{R.choice(WORDS)}/{R.choice(WORDS)}.py"
        arg = {"Bash": {"command": R.choice(["make test", "git status --short", "python3 -m unittest " + R.choice(WORDS), "grep -rn " + R.choice(WORDS) + " src", "git diff --stat"] + ["sleep 90 && tail -5 var/build.log"] * (R.random() < 0.15))}, "Read": {"file_path": path}, "Edit": {"file_path": path, "old_string": R.choice(WORDS), "new_string": R.choice(WORDS)}, "Grep": {"pattern": R.choice(WORDS), "path": "src"}}[kind]
        bad = R.random() < 0.06; began = t; t += dt.timedelta(seconds=R.expovariate(1 / 6) + 90 * ("sleep" in arg.get("command", "")))
        body = ("Exit code 1\n" + R.choice(["FAILED: 2 tests", "No such file or directory", "ModuleNotFoundError: No module named 'pytest'"]) + "\n" if bad else "") + text(mean)
        no = not helper and R.random() < 0.004   # the person says no
        yield "call", t, (kind, arg, "The user doesn't want to proceed with this tool use. The tool use was rejected." if no else body, began, no), bad or no
    yield "say", t + dt.timedelta(seconds=4), R.choice(SAY), None
def write(path, records):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        for r in records: f.write(json.dumps(r, separators=(",", ":")) + "\n")  # Without spaces, as the agents write. ccusage finds nothing otherwise.
def claude(cwd, sid, st, agent=None):
    prev = None
    for kind, t, x, bad in st:
        base = {"sessionId": sid, "cwd": cwd, "version": "2.1.0", "isSidechain": bool(agent), "gitBranch": "main", **({"agentId": agent} if agent else {"entrypoint": "cli"})}
        use = {"input_tokens": 4, "output_tokens": R.randint(40, 900), "cache_creation_input_tokens": R.randint(300, 4000), "cache_read_input_tokens": R.randint(14000, 150000)}
        def rec(ty, m, **k):
            nonlocal prev
            r = {"type": ty, "uuid": uid(), "timestamp": iso(t), **base, "message": m, "parentUuid": prev, **k}; prev = r["uuid"]; return r
        if kind == "user": yield rec("user", {"role": "user", "content": x}, origin={"kind": "human"})
        elif kind == "say": yield rec("assistant", {"role": "assistant", "id": "msg_" + uid()[:12], "model": "claude-opus-4-5", "content": [{"type": "text", "text": x}], "usage": use})
        else:
            i = "toolu_" + uid().replace("-", "")[:20]
            end, t = t, x[3]; yield rec("assistant", {"role": "assistant", "id": "msg_" + uid()[:12], "model": "claude-opus-4-5", "content": [{"type": "tool_use", "id": i, "name": x[0], "input": x[1]}], "usage": use, "stop_reason": "tool_use"})
            t = end; yield rec("user", {"role": "user", "content": [{"type": "tool_result", "tool_use_id": i, "content": x[2], "is_error": bad}]}, toolUseResult={"stdout": x[2], "stderr": ""}, **({"toolDenialKind": "user-rejected"} if x[4] else {}))
def codex(cwd, sid, st):
    first = True; tot = 0
    for kind, t, x, bad in st:
        e = lambda ty, p: {"timestamp": iso(t), "type": ty, "payload": p}
        if first: first = False; turn = uid(); yield e("session_meta", {"id": sid, "cwd": cwd, "cli_version": "0.99.0", "source": "cli"}); yield e("turn_context", {"turn_id": turn, "cwd": cwd, "approval_policy": "on-request", "model": "gpt-5.1-codex", "sandbox_policy": {"type": "workspace-write", "network_access": False}})
        if kind == "user": yield e("response_item", {"type": "message", "role": "user", "content": [{"type": "input_text", "text": x}]}); yield e("event_msg", {"type": "user_message", "message": x})
        elif kind == "say": yield e("response_item", {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": x}]}); yield e("event_msg", {"type": "agent_message", "message": x})
        else:
            i = "call_" + uid().replace("-", "")[:20]; cmd = x[1].get("command") or "sed -n '1,200p' " + x[1].get("file_path", x[1].get("path", "src")); code = int(bad)
            yield e("response_item", {"type": "function_call", "call_id": i, "name": "exec_command", "status": "completed", "arguments": json.dumps({"cmd": cmd, "workdir": cwd})})
            yield e("event_msg", {"type": "item_completed", "started_at_ms": ms(x[3]), "completed_at_ms": ms(t), "item": {"type": "CommandExecution", "id": i, "command": ["bash", "-lc", cmd], "cwd": cwd, "status": "declined" if x[4] else "failed" if bad else "completed", "exit_code": code, "aggregated_output": "rejected by user" if x[4] else x[2]}})
            yield e("response_item", {"type": "function_call_output", "call_id": i, "output": f"Process exited with code {code}\nOutput:\n{x[2]}"})
            o = R.randint(40, 700); tot += o; u = {"input_tokens": 15000, "cached_input_tokens": 14000, "output_tokens": o, "reasoning_output_tokens": 0, "total_tokens": 15000 + o}; yield e("event_msg", {"type": "token_count", "info": {"total_token_usage": {**u, "output_tokens": tot}, "last_token_usage": u}})
def copilot(cwd, sid, st):
    prev = None; first = True
    for kind, t, x, bad in st:
        def e(ty, d):
            nonlocal prev
            r = {"type": ty, "id": uid(), "parentId": prev, "timestamp": iso(t), "data": d}; prev = r["id"]; return r
        if first: first = False; yield e("session.start", {"sessionId": sid, "version": 1, "context": {"cwd": cwd}, "copilotVersion": "0.0.390", "producer": "copilot-agent", "startTime": iso(t)})
        if kind == "user": yield e("user.message", {"content": x, "attachments": []})
        elif kind == "say": yield e("assistant.message", {"messageId": uid(), "content": x, "toolRequests": []})
        else:
            i = "call_" + uid().replace("-", "")[:20]; a = {"command": x[1].get("command") or "cat " + x[1].get("file_path", "src")}
            yield e("assistant.message", {"messageId": uid(), "content": "", "toolRequests": [{"toolCallId": i, "name": "bash", "arguments": a, "type": "function"}]})
            yield e("tool.execution_start", {"toolCallId": i, "toolName": "bash", "arguments": a}); yield e("tool.execution_complete", {"toolCallId": i, "success": not bad, "shellExecution": {"exitCode": int(bad)}, "result": {"content": x[2]}})
            yield e("session.usage_record", {"usage": {"model": "gpt-5.1", "inputTokens": 15000, "outputTokens": R.randint(40, 700), "cacheWriteTokens": 300, "cacheReadTokens": 14000, "reasoningTokens": 0}})
def plant(st, word):
    """Puts a word that is nowhere else into what the person says first."""
    for k, t, x, b in st: yield (k, t, x + f" ({word})", b) if k == "user" and word else (k, t, x, b); word = word if k != "user" else ""
n = max(3, round(237 * scale)); mains = []
for i in range(n):
    calls = 3805 if i == 0 and scale >= 1 else min(3000, max(2, int(R.lognormvariate(math.log(14), 1.9))))
    agent = "claude" if i == 0 else R.choices(["claude", "codex", "copilot"], [64, 25, 11])[0]
    corp = i % 8 == 3; cwd = "/work/corp/" + R.choice(PRIVATE) if corp else "/work/own/" + R.choices(PROJECTS, [1 / (k + 1) for k in range(16)])[0]
    start = END - dt.timedelta(days=R.random() * 14)
    if R.random() < 0.9: start = start.replace(hour=min(23, max(7, int(R.gauss(14, 4)))))   # nights are quiet
    start = min(start, END - dt.timedelta(hours=1)); sid = uid(); word = "zqprivate" if corp else "heliotrope" if i in (5, 6, 14) else ""
    st = lambda c=calls, s=start, m=(26000 if agent == "claude" else 60000 if agent == "codex" else 7500): steps(c, s, m)
    if agent == "claude": write(f"{home}/.claude/projects/{cwd.replace('/', '-')}/{sid}.jsonl", claude(cwd, sid, plant(st(), word))); mains.append((cwd, sid, start))
    elif agent == "codex": write(f"{home}/.codex/sessions/{start:%Y/%m/%d}/rollout-{start:%Y-%m-%dT%H-%M-%S}-{sid}.jsonl", codex(cwd, sid, plant(st(), word)))
    else: write(f"{home}/.copilot/session-state/{sid}/events.jsonl", copilot(cwd, sid, plant(st(), word)))
for i in range(round(659 * scale)):
    cwd, sid, start = R.choice(mains); a = "a" + uid().replace("-", "")[:16]; d = f"{home}/.claude/projects/{cwd.replace('/', '-')}/{sid}/subagents"
    write(f"{d}/agent-{a}.jsonl", claude(cwd, sid, steps(min(1500, max(3, int(R.lognormvariate(math.log(90), 1.0)))), start + dt.timedelta(minutes=R.random() * 90), 22000, True), a))
    json.dump({"agentType": "general-purpose", "description": "look into " + R.choice(PARTS)}, open(f"{d}/agent-{a}.meta.json", "w"))
