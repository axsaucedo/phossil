"""Calls, failures, refusals, stops, waiting and tokens in Copilot session files. Prints counts only.

usage: python3 -I copilot.py [days]
The fixed words come from github/copilot-sdk nodejs/src/generated/session-events.ts.
"""
import collections, datetime, json, os, re, statistics, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shape import files

C = collections.Counter
TOOLS = set("""bash read_bash write_bash stop_bash list_bash view edit create apply_patch grep rg glob task read_agent
list_agents write_agent stop_agent web_fetch web_search fetch_copilot_cli_documentation ask_user report_intent
store_memory sql skill exit_plan_mode task_complete str_replace_editor update_todo""".split())
VALUES = set("""approved approved-for-session approved-for-location approved-read-only-for-session cancelled denied-by-rules
denied-no-approval-rule-and-could-not-request-from-user denied-interactively-by-user
denied-by-content-exclusion-policy denied-by-permission-request-hook assisted_approval human_response host_policy
unattended_fallback authorization_carry_forward user_initiated remote_command user_abort autopilot_credit_limit
routine error interactive plan autopilot shell idle steering queued sync async background foreground failure denied
rejected timeout agent_completed agent_idle shell_completed shell_detached_completed new_inbox_message
instruction_discovered completed failed read write mcp memory url custom-tool hook True False None
autopilot-continuation user system command commands path extension-management
extension-permission-access workflow""".split())
USAGE = set("""inputTokens outputTokens cacheReadTokens cacheWriteTokens reasoningTokens model apiCallId providerCallId
messageId requestId serviceRequestId turnId interactionId initiator cost duration copilotUsage quotaSnapshots
parentToolCallId reasoningEffort responseId agentId usage""".split())
CAUSES = [
    ("timeout", r"timed? ?out|timeout|deadline exceeded"),
    ("edit mismatch", r"no match found|old_str|multiple matches|did not match|failed to find|patch"),
    ("permission", r"permission denied|operation not permitted|not allowed|forbidden|unauthori[sz]ed|\b40[13]\b|denied"),
    ("not found", r"no such file|not found|cannot find|does not exist|unknown revision|no module named|\b404\b"),
    ("network", r"could not resolve|connection (refused|reset|error)|network|fetch failed|\bdns\b|\bssl\b"),
    ("bad arguments", r"usage:|unrecogni[sz]ed|invalid|unknown (option|flag|command)|missing required|required|syntax ?error|parse error"),
]
SLEEP = re.compile(r"\bsleep\s+[\d.]+")
LOOP = re.compile(r"\b(while|until|for)\b[\s\S]*\bsleep\b")
# Only at the start of a command: "make | tail" is work, "tail log" is a look at something running.
STATUS = re.compile(r"(?:^|[;&\n(]\s*)(gh (run|pr) (view|checks|list|watch)|ps|pgrep|kubectl get|docker ps|tail|ph (wait|list|status|read)|tmux capture-pane)\b")


def val(v):
    v = str(v)
    return v if v in VALUES else "other"


def when(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def cause(t):
    for name, rx in CAUSES:
        if re.search(rx, t, re.I):
            return name
    return None


def union(spans):
    total, end = 0.0, float("-inf")
    for a, b in sorted(spans):
        total += max(0, b - max(a, end))
        end = max(end, b)
    return total


def hours(x):
    return round(x / 3600, 2)


out, spans, ages, inside = collections.defaultdict(C), collections.defaultdict(list), [], []
usage_ids, usage_n, seen = C(), 0, {}
rec_file, call_file = {}, {}
for p in files(int(sys.argv[1]) if len(sys.argv) > 1 else 30):
    recs = [json.loads(l) for l in open(p, encoding="utf-8", errors="replace")]
    ts = [when(r["timestamp"]) for r in recs]
    out["order"]["steps back in time"] += sum(b < a for a, b in zip(ts, ts[1:]))
    ids = set()
    for r in recs:
        out["order"]["parentId is an earlier record" if r.get("parentId") in ids else "parentId is empty" if not r.get("parentId") else "parentId unknown"] += 1
        ids.add(r["id"])
    out["order"]["repeated record id"] += len(recs) - len(ids)
    ages.append((os.path.getmtime(p) - max(ts), max(ts) - min(ts)))
    starts, done, perms, asks, mine, msgids = {}, {}, {}, set(), [], {}
    agents, wrote, wait_last, ends = {}, 0, None, 0
    shutdowns, counts, uses, prev_end = [], C(), 0, {}
    for r in recs:
        d = r.get("data") or {}
        if r["type"] == "assistant.message":
            for f in ("apiCallId", "messageId", "requestId"):
                if d.get(f):
                    msgids[d[f]] = (f, len(d.get("toolRequests") or []))
    byid = {r["id"]: r for r in recs}
    copied = sum(rec_file.setdefault(r["id"], p) != p for r in recs)
    out["records also in an earlier read file"]["records"] += copied
    out["records also in an earlier read file"]["files that have some"] += copied > 0
    turns = {}
    for r in recs:
        a = r.get("agentId")
        if r["type"] == "assistant.turn_start":
            turns[a] = [0, 0]
        elif r["type"] == "session.usage_record" and a in turns:
            turns[a][0] += 1
        elif r["type"] == "assistant.message" and a in turns:
            turns[a][1] += 1
        elif r["type"] == "assistant.turn_end" and a in turns:
            x = turns.pop(a)
            out["one turn holds"][f"{min(x[0], 2)} usage records, {min(x[1], 2)} answers"] += 1
    for r in recs:
        k, d, t = r["type"], r.get("data") or {}, when(r["timestamp"])
        if k == "session.start":
            out["start has"].update(f for f in ("cwd", "gitRoot", "repository", "branch") if (d.get("context") or {}).get(f))
            out["start has"]["detachedFromSpawningParentSessionId"] += bool(d.get("detachedFromSpawningParentSessionId"))
            out["folder name is the session id"][str(d.get("sessionId")) in p] += 1
        elif k == "session.resume":
            out["resume"]["eventCount equals records before it" if d.get("eventCount") == recs.index(r) else "eventCount differs"] += 1
        elif k == "subagent.started":
            agents[r.get("agentId")] = d.get("toolCallId")
            out["subagent.started"]["has agentId" if r.get("agentId") else "no agentId"] += 1
            out["subagent.started"]["toolCallId is a call of the file" if d.get("toolCallId") in starts else "toolCallId unknown"] += 1
            out["subagent executionMode"][val(d.get("executionMode"))] += 1
        elif k == "tool.execution_start":
            name = d.get("toolName") if d.get("toolName") in TOOLS else "mcp" if d.get("mcpServerName") else "other"
            a = d.get("arguments") if isinstance(d.get("arguments"), dict) else {}
            starts[d["toolCallId"]] = (name, t, a)
            out["call id also in an earlier read file"][call_file.setdefault(d["toolCallId"], p) != p] += 1
            if d.get("parentToolCallId"):
                out["parentToolCallId"]["is a known agent call" if d["parentToolCallId"] in agents.values() else "unknown"] += 1
                out["parentToolCallId"]["record also has agentId"] += bool(r.get("agentId"))
            elif r.get("agentId"):
                out["parentToolCallId"]["absent but agentId present"] += 1
            if name in ("bash", "task"):
                out[name + " mode"][val(a.get("mode"))] += 1
                out[name + " mode"]["detach"] += bool(a.get("detach"))
        elif k == "tool.execution_complete":
            name, t0, a = starts.get(d["toolCallId"], ("no start", t, {}))
            done[d["toolCallId"]] = d
            spans["call " + name].append((t0, t))
            mine.append((t0, t))
            ok = d.get("success")
            err = d.get("error") or {}
            out["success by tool, " + str(ok)][name] += 1
            ec = (d.get("shellExecution") or {}).get("exitCode")
            if name in ("bash", "read_bash"):
                out[name + ": success / exit code"][f"{ok} / " + ("no code" if ec is None else "0" if ec == 0 else "non-zero")] += 1
                if a.get("mode") == "async" or ec is None:
                    out[name + " without exit code"]["async" if a.get("mode") == "async" else "sync or none"] += 1
            body = str(err.get("message") or "")
            res = d.get("result")
            txt = res if isinstance(res, str) else str((res or {}).get("content") or "")
            if ec:
                out["exit code"]["1" if ec == 1 else "2" if ec == 2 else "126" if ec == 126 else "127" if ec == 127 else "124 to 143" if 124 <= ec <= 143 else "other"] += 1
                body = txt[-1500:]
                out["exit 1, nearly no text"]["yes" if ec == 1 and len(txt) < 60 else "no"] += 1
                out["cause, non-zero exit"][cause(body) or "non-zero exit"] += 1
                out["cause, non-zero exit, last 300 characters only"][cause(body[-300:]) or "non-zero exit"] += 1
            if ok is False:
                out["error.code"][val(err.get("code"))] += 1
                out["cause, success false"][cause(body) or "other"] += 1
                out["words of success false"]["denied or rejected" if re.search(r"denied|rejected|not permitted by", body[:300], re.I) else "none"] += 1
            if name in ("bash", "read_bash") and ec is None:
                m = re.search(r"exit(?:ed)?(?: with)?(?: exit)? code:? ?(-?\d+)", txt[-400:], re.I)
                out["shell result without exitCode says"]["code 0" if m and m.group(1) == "0" else "code non-zero" if m else "still running" if re.search(r"still running|running in|in background|shellId", txt, re.I) else "nothing"] += 1
            pr = perms.get(d["toolCallId"])
            if pr and not pr.startswith("approved"):
                out["refused call then"][pr + " success " + str(ok) + " code " + val(err.get("code"))] += 1
            cmd = str(a.get("command") or "") if name == "bash" else ""
            w = ("loop with sleep" if LOOP.search(cmd) else "sleep" if SLEEP.search(cmd) else "status command" if STATUS.search(cmd)
                 else "read of a running shell" if name == "read_bash" else "read of an agent" if name == "read_agent" else None)
            if w:
                out["waiting"][w] += 1
                spans["wait: " + w].append((t0, t))
                counts[cmd] += w == "status command"
                key = (name, cmd or json.dumps(a, sort_keys=True))
                out["waiting"]["same waiting call as the one before"] += key == wait_last
                wait_last = key
            else:
                wait_last = None
        elif k == "permission.requested":
            q = d.get("permissionRequest") or {}
            asks.add(d.get("requestId"))
            perms["req " + str(d.get("requestId"))] = q.get("toolCallId")
            out["permission request kind"][val(q.get("kind"))] += 1
            up = byid.get(r.get("parentId")) or {}
            out["permission request follows"][up.get("type") if up.get("type") in ("tool.execution_start", "hook.end", "external_tool.requested", "permission.completed", "permission.requested", "tool.execution_complete") else "other"] += 1
            out["promptRequest has toolCallId"][bool((d.get("promptRequest") or {}).get("toolCallId"))] += 1
            out["permission request has toolCallId"][bool(q.get("toolCallId"))] += 1
            out["permission resolvedByHook"][val(d.get("resolvedByHook"))] += 1
        elif k == "permission.completed":
            kind = val((d.get("result") or {}).get("kind"))
            if not kind.startswith("approved"):
                nxt = next((x for x in recs[recs.index(r):] if x["type"] in ("tool.execution_complete", "external_tool.completed")), None)
                out["after a refusal, the next ended call"][kind + ": " + ("none" if not nxt else nxt["type"] + " success " + str(nxt["data"].get("success")) + (" within 1 s" if when(nxt["timestamp"]) - t < 1 else " later"))] += 1
                out["refusal names its call"][bool(d.get("toolCallId") or perms.get("req " + str(d.get("requestId"))))] += 1
            q = next((x["data"].get("permissionRequest") or {} for x in recs if x["type"] == "permission.requested" and x["data"].get("requestId") == d.get("requestId")), {})
            out["permission kind and result"][val(q.get("kind")) + ": " + kind] += 1
            out["permission result"][kind + " by " + val(d.get("decisionSource"))] += 1
            call = d.get("toolCallId") or perms.get("req " + str(d.get("requestId")))
            if call:
                perms[call] = kind
        elif k == "hook.end":
            o = d.get("output") if isinstance(d.get("output"), dict) else {}
            out["hook"]["permissionDecision " + ("deny" if o.get("permissionDecision") == "deny" else "ask" if o.get("permissionDecision") == "ask" else "allow" if o.get("permissionDecision") == "allow" else "absent")] += 1
            out["hook"]["success " + str(d.get("success"))] += 1
            out["hook output fields"].update(f if f in ("permissionDecision", "permissionDecisionReason", "additionalContext", "modifiedArgs", "modifiedResult", "decision", "behavior", "reason", "hookSpecificOutput", "systemMessage", "suppressOutput", "continue") else "other" for f in o)
        elif k == "abort":
            out["abort reason"][val(d.get("reason"))] += 1
            out["abort"]["with a call still open"] += bool(set(starts) - set(done))
        elif k == "user.message":
            out["user.message flags"].update(["delivery " + val(d.get("delivery")), "agentAuthored " + str(d.get("agentAuthored")), "agentId " + ("set" if r.get("agentId") else "none") + ", parentAgentTaskId " + ("set" if d.get("parentAgentTaskId") else "none")])
            src = str(d.get("source"))
            src = "absent" if d.get("source") is None else "skill-..." if src.startswith("skill-") else val(src)
            out["user.message"]["source " + src + (", in subagent" if r.get("agentId") or d.get("parentAgentTaskId") in agents else ", main")
                                + (", agentMode set" if d.get("agentMode") else ", no agentMode")] += 1
            if d.get("isAutopilotContinuation"):
                out["user.message"]["autopilot continuation"] += 1
        elif k == "system.notification":
            q = d.get("kind") or {}
            out["system.notification"][val(q.get("type"))] += 1
        elif k == "session.usage_record":
            usage_n += 1
            u = d.get("usage") or {}
            out["usage_record data fields"].update(f if f in USAGE else "other" for f in d)
            out["usage_record usage fields"].update(f if f in USAGE else "other" for f in u)
            hit = [(f, msgids[v][0]) for x in (d, u) for f, v in x.items() if f in USAGE and isinstance(v, str) and v in msgids]
            out["usage_record names an answer"][" = ".join(hit[0]) if hit else "no"] += 1
            up = byid.get(r.get("parentId")) or {}
            out["usage_record comes after"][up.get("type") if up.get("type") in ("assistant.message", "assistant.turn_start", "assistant.turn_end", "session.usage_record", "session.usage_checkpoint", "hook.end", "tool.execution_complete", "tool.execution_start") else "other"] += 1
            if up.get("type") == "assistant.message":
                out["usage_record after an answer"]["same agentId" if up.get("agentId") == r.get("agentId") else "other agentId"] += 1
                if up["data"].get("outputTokens") is not None:
                    out["usage_record after an answer"]["outputTokens equal" if up["data"]["outputTokens"] == u.get("outputTokens") else "outputTokens differ"] += 1
            pid = u.get("providerCallId")
            if pid:
                now = (p, u.get("inputTokens"), u.get("outputTokens"))
                if pid in seen and seen[pid][0] != p:
                    out["tokens counted twice over files"].update({"outputTokens": u.get("outputTokens") or 0})
                if pid in seen:
                    out["repeated providerCallId"][("same file" if seen[pid][0] == p else "another file") + (", same tokens" if seen[pid][1:] == now[1:] else ", other tokens")] += 1
                seen[pid] = now
            for f in ("apiCallId", "providerCallId", "serviceRequestId"):
                if u.get(f):
                    out["usage id seen before"][f + (" yes" if (f, u[f]) in usage_ids else " no")] += 1
                    usage_ids[(f, u[f])] += 1
            if hit:
                n = msgids[next(v for x in (d, u) for f, v in x.items() if isinstance(v, str) and v in msgids)][1]
                out["calls in the answer a usage_record names"][min(n, 3)] += 1
            uses += u.get("outputTokens") or 0
            out["tokens, usage_record"].update({f: u.get(f) or 0 for f in ("inputTokens", "outputTokens", "cacheReadTokens")})
        elif k == "session.shutdown":
            ends += 1
            out["shutdown"][val(d.get("shutdownType"))] += 1
            shutdowns.append(sum((m.get("usage") or {}).get("outputTokens", 0) for m in (d.get("modelMetrics") or {}).values()))
            out["shutdown outputTokens against usage_records so far"]["no usage_records" if not uses else "equal" if uses == shutdowns[-1] else "shutdown less" if shutdowns[-1] < uses else "shutdown more"] += 1
    out["same status command three times or more in a file"]["yes" if any(n > 2 for n in counts.values()) else "no"] += 1
    out["shutdowns per file"][min(ends, 3)] += 1
    if len(shutdowns) > 1:
        out["later shutdown outputTokens"]["never smaller" if shutdowns == sorted(shutdowns) else "smaller at least once"] += 1
    if any(r["type"] == "session.usage_record" for r in recs):
        out["files"]["with usage_record"] += 1
    out["calls"]["started"] += len(starts)
    out["calls"]["without an end"] += len(set(starts) - set(done))
    inside.append((sum(b - a for a, b in mine), union(mine)))

print("files", len(ages))
for k in sorted(out):
    print(k + ":", dict(out[k].most_common()))
print("usage records", usage_n)
print("seconds from last record to file date: median", round(statistics.median(a for a, _ in ages), 1), "max", round(max(a for a, _ in ages), 1),
      "over an hour", sum(a > 3600 for a, _ in ages), "earlier by over 1 s", sum(a < -1 for a, _ in ages))
print("hours, plain sum against union inside each file", hours(sum(a for a, _ in inside)), hours(sum(b for _, b in inside)))
for k, s in sorted(spans.items()):
    d = [b - a for a, b in s]
    print("hours", k, "n", len(s), "sum", hours(sum(d)), "union over all files", hours(union(s)))
