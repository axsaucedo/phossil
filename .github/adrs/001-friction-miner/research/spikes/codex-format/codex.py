"""Calls, failures, refusals, stops, waiting and tokens in Codex session files. Prints counts only.

usage: python3 -I codex.py [days]
The fixed words come from openai/codex: code_mode/mod.rs, tools/context.rs, tools/events.rs, tools/approvals.rs.
"""
import collections, datetime, json, os, re, statistics, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shape import files

C = collections.Counter
TOOLS = set("""exec wait exec_command write_stdin apply_patch shell shell_command update_plan view_image sleep
spawn_agent wait_agent send_input send_message followup_task close_agent resume_agent interrupt_agent list_agents
request_user_input request_permissions tool_search web_search current_time""".split())
ITEMS = set("""UserMessage FunctionCallOutput HookPrompt AgentMessage Plan Reasoning CommandExecution DynamicToolCall
CollabAgentToolCall SubAgentActivity WebSearch ImageView Extension ImageGeneration EnteredReviewMode
ExitedReviewMode FileChange McpToolCall ContextCompaction Sleep""".split())
VALUES = set("""completed failed declined in_progress incomplete interrupted replaced review_ended budget_limited
user subagent guardian_review memory_consolidation cli vscode exec mcp unknown subAgent legacy paginated
agent unified_exec_startup unified_exec_interaction user_shell started interacted never on-request untrusted
on-failure granular auto_review guardian_subagent developer assistant system True False None 0 1 2""".split())
KIND_PREFIX = re.compile(r"^(user|generic|guardian|skills?|hooks?|environment|world_state|agents_md|unknown)\b")
# First match wins. Text is searched only in calls already marked as failed.
CAUSES = [
    ("timeout", r"timed? ?out|timeout|deadline exceeded"),
    ("edit mismatch", r"failed to find expected lines|failed to find context|apply_patch verification failed|patch does not apply|string not found"),
    ("permission", r"permission denied|operation not permitted|not allowed|forbidden|unauthori[sz]ed|\b40[13]\b"),
    ("not found", r"no such file|not found|cannot find|does not exist|unknown revision|no module named|\b404\b"),
    ("network", r"could not resolve|connection (refused|reset|error)|network|\bdns\b|\bssl\b"),
    ("bad arguments", r"usage:|unrecogni[sz]ed|invalid (option|argument)|unknown (option|flag|command)|missing required|syntax ?error|parse error"),
]
SLEEP = re.compile(r"\bsleep\s+[\d.]+")
LOOP = re.compile(r"\b(while|until|for)\b[\s\S]*\bsleep\b")
# Only at the start of a command: "make | tail" is work, "tail log" is a look at something running.
STATUS = re.compile(r"(?:^|[;&\n(]\s*)(gh (run|pr) (view|checks|list|watch)|ps|pgrep|kubectl get|docker ps|tail|ph (wait|list|status|read)|tmux capture-pane)\b")


def val(v):
    v = str(v)
    return v if v in VALUES else "other"


def text(o):
    if isinstance(o, list):
        return "\n".join(str(x.get("text", "")) for x in o if isinstance(x, dict))
    return o if isinstance(o, str) else ""


def when(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def cmd_text(it):
    c = it.get("command")
    return c[-1] if isinstance(c, list) and c else ""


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


out = collections.defaultdict(C)
spans = collections.defaultdict(list)
persession = []
ages, seen_resp, resp_total, resp_dup = [], {}, 0, 0
ids, parents, versions = set(), [], set()
call_file = {}
mix = C()
for p in files(int(sys.argv[1]) if len(sys.argv) > 1 else 30):
    if not p.endswith(".jsonl"):
        continue
    recs = [json.loads(l) for l in open(p, encoding="utf-8", errors="replace")]
    if not recs:
        continue
    ts = [when(r["timestamp"]) for r in recs if r.get("timestamp")]
    out["order"]["time goes backwards"] += sum(b < a for a, b in zip(ts, ts[1:]))
    ords = [r.get("ordinal") for r in recs]
    out["order"]["ordinal rises in file"] += all(isinstance(a, int) and isinstance(b, int) and b > a for a, b in zip(ords, ords[1:]))
    ages.append((os.path.getmtime(p) - ts[-1], os.path.getmtime(p) - ts[0], ts[-1] - ts[0]))
    metas = [r["payload"] for r in recs if r["type"] == "session_meta"]
    if metas:
        m = metas[0]
        ids.add(m.get("id"))
        out["session_meta per file"][len(metas) if len(metas) < 4 else "4+"] += 1
        out["thread_source"][val(m.get("thread_source"))] += 1
        out["source is"][val(m["source"]) if isinstance(m.get("source"), str) else type(m.get("source")).__name__] += 1
        out["history_mode"][val(m.get("history_mode"))] += 1
        out["first meta id in file name"][str(m.get("id")) in p] += 1
        for k in ("parent_thread_id", "forked_from_id"):
            if m.get(k):
                parents.append((k, m[k]))
        for x in metas:
            versions.add(x.get("cli_version"))
        out["cwd differs between meta and turn"][any(r["payload"].get("cwd") != m.get("cwd") for r in recs if r["type"] == "turn_context")] += 1
    calls, done, turn_end, last_status, fspans = {}, set(), {}, None, []
    cmd_turns = []
    execs, nested, counts = [], [], C()
    last_total, turn, exec_turns = 0, None, set()
    if len(metas) > 1:
        out["second session_meta is the parent"][metas[1].get("id") == metas[0].get("parent_thread_id")] += 1
    for r in recs:
        k, pay = r["type"], r.get("payload") or {}
        t = when(r["timestamp"])
        if k == "turn_context":
            out["approval_policy"][val(pay.get("approval_policy")) if isinstance(pay.get("approval_policy"), str) else "object"] += 1
            out["approvals_reviewer"][val(pay.get("approvals_reviewer"))] += 1
        elif k == "token_usage_record":
            resp_total += 1
            u = pay.get("usage") or {}
            if pay.get("response_id") in seen_resp:
                resp_dup += 1
                out["repeated response"]["same file" if seen_resp[pay["response_id"]] == p else "another file"] += 1
            else:
                seen_resp[pay.get("response_id")] = p
                out["tokens once"].update({f: u.get(f, 0) for f in ("input_tokens", "cached_input_tokens", "output_tokens")})
            out["tokens all lines"].update({f: u.get(f, 0) for f in ("input_tokens", "cached_input_tokens", "output_tokens")})
            out["token record thread"]["own" if metas and pay.get("thread_id") == metas[0].get("id") else "another"] += 1
        elif k == "response_item":
            kind = pay.get("type")
            if "status" in pay:
                out["status of " + kind if kind in ("message", "function_call", "custom_tool_call", "local_shell_call", "web_search_call", "tool_search_call", "tool_search_output") else "status of other"][val(pay["status"])] += 1
            if kind in ("function_call", "custom_tool_call"):
                name = pay.get("name") if pay.get("name") in TOOLS else "other"
                out["call id also in an earlier read file"][call_file.setdefault(pay["call_id"], p) != p] += 1
                if name == "exec":
                    exec_turns.add(turn)
                calls[pay["call_id"]] = (name, t, pay.get("input") or pay.get("arguments") or "")
                out["model calls"][name] += 1
            elif kind in ("function_call_output", "custom_tool_call_output"):
                done.add(pay.get("call_id"))
                name, t0, src = calls.get(pay.get("call_id"), ("no call", t, ""))
                o = text(pay.get("output"))
                first = o.split("\n", 1)[0]
                mark = ("Script completed" if first.startswith("Script completed") else "Script failed" if first.startswith("Script failed")
                        else "Script running" if first.startswith("Script running") else "Script terminated" if first.startswith("Script terminated")
                        else "aborted by user" if "aborted by user" in o[:200] else "exit code line" if re.search(r"^(Process exited with code|Exit code:) ?-?\d+", o[:400], re.M)
                        else "running session line" if re.search(r"^Process running with session ID", o[:400], re.M)
                        else "Wall time line only" if o.startswith("Wall time") else "no mark")
                out["output mark, " + name][mark] += 1
                spans["model call " + name].append((t0, t))
                if name == "exec":
                    execs.append((t0, t, mark))
                fspans.append((t0, t))
            elif kind == "message" and pay.get("role") == "user":
                src = metas[0].get("source") if metas else None
                out["user role messages in source"][val(src) if isinstance(src, str) else "subagent"] += 1
                meta = pay.get("internal_chat_message_metadata_passthrough") or {}
                kinds = meta.get("content_item_kinds") if isinstance(meta, dict) else None
                for x in kinds or ["(none)"]:
                    pre = KIND_PREFIX.match(str(x))
                    out["user role content kind"][pre.group(1) if pre else "(none)" if x == "(none)" else "other"] += 1
                body = text(pay.get("content")).lstrip()
                tag = re.match(r"<(environment_context|user_instructions|turn_aborted|subagent_notification|skill|user_shell_command|recommended_plugins|INSTRUCTIONS|hook_prompt)\b", body)
                out["user role text starts with"]["<" + tag.group(1) + ">" if tag else "# AGENTS.md" if body.startswith("# AGENTS.md") else "plain"] += 1
        elif k == "event_msg":
            kind = pay.get("type")
            if kind == "turn_aborted":
                out["turn_aborted reason"][val(pay.get("reason"))] += 1
                src = metas[0].get("source") if metas else None
                out["interrupted in source"][val(src) if isinstance(src, str) else "subagent"] += 1
            elif kind == "token_count":
                tot = ((pay.get("info") or {}).get("total_token_usage") or {}).get("output_tokens", 0)
                out["token_count total"]["falls" if tot < last_total else "same as before" if tot == last_total else "rises"] += 1
                last_total = tot
            elif kind == "task_started":
                turn = pay.get("turn_id")
                turn_end[pay.get("turn_id")] = "no end"
            if kind in ("task_complete", "turn_aborted"):
                turn_end[pay.get("turn_id")] = "complete" if kind == "task_complete" else "aborted"
                if pay.get("error"):
                    out["turn end error"][kind] += 1
            if kind == "item_completed":
                it = pay.get("item") or {}
                ty = it.get("type") if it.get("type") in ITEMS else "other"
                out["items"][ty] += 1
                dur = it.get("duration")
                secs = dur.get("secs", 0) + dur.get("nanos", 0) / 1e9 if isinstance(dur, dict) else None
                a, b = pay.get("started_at_ms"), pay.get("completed_at_ms")
                if ty in ("CommandExecution", "FileChange", "McpToolCall", "CollabAgentToolCall", "DynamicToolCall", "WebSearch", "Extension"):
                    out["item has"][ty + " started_at_ms" if a else ty + " no started_at_ms"] += 1
                    out["item id"][ty + (" is a model call_id" if it.get("id") in calls else " is not a model call_id")] += 1
                    st = val(it.get("status"))
                    if ty == "Extension":
                        kd = it.get("kind") if it.get("kind") in ("clock.sleep", "web.search", "image_gen.generation") else "other"
                        out["extension kind"][kd + " " + st] += 1
                        if a and b:
                            spans["extension " + kd].append((a / 1e3, b / 1e3))
                    if ty == "CommandExecution":
                        out["command item id also in an earlier read file"][call_file.setdefault(it.get("id"), p) != p] += 1
                        nested.append((a / 1e3, st))
                        cmd_turns.append((pay.get("turn_id"), st))
                        out["exec item id"]["starts with exec-" if str(it.get("id")).startswith("exec-") else "starts with call_" if str(it.get("id")).startswith("call_") else "other"] += 1
                    out["item status " + ty][st] += 1
                    if a and b:
                        spans["item " + ty].append((a / 1e3, b / 1e3))
                    body = "\n".join(str(it.get(f) or "") for f in ("aggregated_output", "stderr", "stdout", "error"))
                    if ty == "McpToolCall":
                        res = it.get("result") or {}
                        out["mcp isError"][val(res.get("isError"))] += 1
                        body += json.dumps(res)[:4000]
                    if st in ("failed", "declined"):
                        rest = "non-zero exit" if it.get("exit_code") else "other"
                        out["cause of " + ty][cause(body[-6000:]) or rest] += 1
                        out["cause of " + ty + ", last 300 characters only"][cause(body[-300:]) or rest] += 1
                        if "rejected by user" in body:
                            out["words in failed item"][ty + " rejected by user"] += 1
                        elif re.search(r"rejected|declined|denied by|blocked by", body[:300]):
                            out["words in failed item"][ty + " other rejection word"] += 1
                if ty == "UserMessage":
                    src = metas[0].get("source") if metas else None
                    out["typed by"]["UserMessage in source " + (val(src) if isinstance(src, str) else "subagent")] += 1
                    out["UserMessage client_id"][bool(it.get("client_id"))] += 1
                if ty == "CommandExecution":
                    ec = it.get("exit_code")
                    out["status by exit code"][st + " / " + ("none" if ec is None else "0" if ec == 0 else "-1" if ec == -1 else "non-zero")] += 1
                    if ec:
                        agg = it.get("aggregated_output") or ""
                        out["failed exit code"]["1 with no output" if ec == 1 and not agg.strip() else "1 with output" if ec == 1 else "126 or 127" if ec in (126, 127) else "124" if ec == 124 else "2" if ec == 2 else "-1" if ec == -1 else "other"] += 1
                    counts[cmd_text(it)] += 1 if STATUS.search(cmd_text(it)) else 0
                    out["command source"][val(it.get("source"))] += 1
                    cmd = it.get("command")
                    cmd = cmd[-1] if isinstance(cmd, list) and cmd else ""
                    w = "loop with sleep" if LOOP.search(cmd) else "sleep" if SLEEP.search(cmd) else "status command" if STATUS.search(cmd) else None
                    out["waiting"][w or "not waiting"] += 1
                    if w and a and b:
                        spans["wait: " + w].append((a / 1e3, b / 1e3))
                    same = w and cmd == last_status
                    out["waiting"]["same waiting command as the one before"] += bool(same)
                    last_status = cmd
                    if secs is not None and a and b:
                        out["duration against ms"]["within 0.5 s" if abs((b - a) / 1e3 - secs) < 0.5 else "further"] += 1
    out["same status command three times or more in a file"]["yes" if any(n > 2 for n in counts.values()) else "no"] += 1
    for a, st in nested:
        n = sum(x <= a <= y for x, y, _ in execs)
        near = min((max(x - a, a - y) for x, y, _ in execs), default=None)
        if n == 0:
            out["command outside is in"][("subagent file" if len(metas) > 1 else "main file") + ", " + st + (", before the first exec call" if execs and a < execs[0][0] else ", after one")] += 1
        if n == 0 and near is not None:
            out["command outside, distance to nearest exec call"]["under 1 s" if near < 1 else "under 10 s" if near < 10 else "more"] += 1
        out["command runs inside"]["one exec call" if n == 1 else "no exec call" if n == 0 else "several exec calls"] += 1
    for tid, st in cmd_turns:
        out["command turn_id"][("a turn with exec calls" if tid in exec_turns else "a turn without") + ", " + st] += 1
    for x, y, mark in execs:
        inner = [st for a, st in nested if x <= a <= y]
        out["exec call: mark / commands inside"][mark + " / " + ("a failed one" if "failed" in inner else "all completed" if inner else "none")] += 1
    for cid in set(calls) - done:
        out["calls without output"][calls[cid][0] + (" in subagent file" if len(metas) > 1 else " in main file")] += 1
    for t in turn_end.values():
        out["turn ends"][t] += 1
    out["call pairing"]["calls"] += len(calls)
    out["call pairing"]["without output"] += len(set(calls) - done)
    persession.append((sum(b - a for a, b in fspans), union(fspans)))

print("versions", len(versions), "files", len(ages))
for k in sorted(out):
    print(k + ":", dict(out[k].most_common()))
for k, x in C(k for k, _ in parents).items():
    print(k, x, "found among files read", sum(i in ids for q, i in parents if q == k))
print("token records", resp_total, "repeated response_id", resp_dup)
print("seconds from last record to file date: median", round(statistics.median(a for a, _, _ in ages), 1), "max", round(max(a for a, _, _ in ages), 1),
      "over an hour", sum(a > 3600 for a, _, _ in ages), "before last record by over 1 s", sum(a < -1 for a, _, _ in ages))
print("hours, plain sum against union inside each file", hours(sum(a for a, _ in persession)), hours(sum(b for _, b in persession)))
for k, s in sorted(spans.items()):
    d = [b - a for a, b in s]
    print("hours", k, "n", len(s), "sum", hours(sum(d)), "union over all files", hours(union(s)), "negative", sum(x < 0 for x in d))
