"""shorten.py PROJECT_FOLDER DAYS OUT_FOLDER [--home DIR] : one short text for each session of one project, and no other.
What the person typed stays whole, a call and its good output are cut, a failed output keeps more. Reads files on this machine only."""
import argparse, datetime, glob, json, os
a = argparse.ArgumentParser(description=__doc__); a.add_argument("project"); a.add_argument("days", type=int); a.add_argument("out"); a.add_argument("--home", default=os.path.expanduser("~")); a = a.parse_args()
home, out, project = a.home, a.out, a.project.rstrip("/")
since = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=a.days)).strftime("%Y-%m-%dT%H:%M")
def folder(r):
    """The working folder a record names. All three agents write it, in three places."""
    return r.get("cwd") or (r.get("payload") or {}).get("cwd") or ((r.get("data") or {}).get("context") or {}).get("cwd")
os.umask(0o077)  # the texts hold what was typed, so only their owner may read them
os.makedirs(out, exist_ok=True)

def cut(s, n):
    s = str(s).strip()
    return s if len(s) <= n else s[: n * 2 // 3] + f" [... {len(s) - n} more ...] " + s[-n // 3:]

def flat(c):
    if isinstance(c, list): return "\n".join(flat(x.get("text") or x.get("content") or x.get("output") or "") if isinstance(x, dict) else str(x) for x in c)
    if isinstance(c, dict): return flat(c.get("content") or c.get("output") or c.get("text") or json.dumps(c))
    return c if isinstance(c, str) else ""

def bad(text): return any(w in text[-3000:] for w in ("Exit code", "exited with code", "Error", "error", "FAILED", "denied", "rejected", "requires approval")) and "exited with code 0" not in text

def rows(path, r):
    t, m, p, d = r.get("type"), r.get("message") or {}, r.get("payload") or {}, r.get("data") or {}
    if ".claude" in path:
        q = r.get("attachment") or {}
        # What is typed while the agent works is stored as an attachment. It is often a correction.
        if q.get("type") == "queued_command" and (q.get("origin") or {}).get("kind") == "human": yield "PERSON, while it worked", flat(q.get("prompt")), 4000
        human = (r.get("origin") or {"kind": "human"}).get("kind") == "human" and not r.get("isMeta") and not r.get("isSidechain")
        c = m.get("content")
        if isinstance(c, str): c = [{"type": "text", "text": c}]
        for b in c or []:
            if b["type"] == "text": yield ("agent" if m.get("role") != "user" else "PERSON" if human else "program"), b["text"], 4000 if m.get("role") == "user" and human else 500
            if b["type"] == "tool_use": yield "call " + b["name"], json.dumps(b["input"]), 300
            if b["type"] == "tool_result": x = flat(b.get("content")); e = b.get("is_error") or bad(x); yield ("FAILED" if b.get("is_error") else "out"), x, 700 if e else 150
    elif ".codex" in path and t in ("response_item", "event_msg"):
        k = p.get("type")
        if k == "user_message": yield "PERSON", p["message"], 4000
        if k == "agent_message": yield "agent", p["message"], 500
        if k in ("function_call", "custom_tool_call"): yield "call " + p["name"], p.get("arguments") or p.get("input"), 300
        if k in ("function_call_output", "custom_tool_call_output"): x = flat(p.get("output")); yield "out", x, 700 if bad(x) else 150
    elif ".copilot" in path:
        if t == "user.message": yield "PERSON", d["content"], 4000
        if t == "assistant.message" and d.get("content"): yield "agent", d["content"], 500
        if t == "tool.execution_start": yield "call " + d["toolName"], json.dumps(d["arguments"]), 300
        if t == "tool.execution_complete": x = flat(d.get("result")); yield ("out" if d.get("success") else "FAILED"), x, 700 if bad(x) or not d.get("success") else 150

files = [f for g in (".claude/projects/**/*.jsonl", ".codex/sessions/**/*.jsonl", ".copilot/session-state/*/events.jsonl") for f in glob.glob(f"{home}/{g}", recursive=True)]
done = []
for f in files:
    text, first, where, here, last = [], None, None, None, ""
    for n, l in enumerate(open(f), 1):
        try: r = json.loads(l)
        except ValueError: continue
        when = r.get("timestamp") or ""; last = max(last, when)
        here = folder(r) or here; where = where or here  # a record without a folder belongs to the last one named
        # Another project is left at its first record, and a session that wanders into one loses that part.
        if here and here != project and not here.startswith(project + "/"):
            if here == where: break
            continue
        for who, s, k in rows(f, r):
            if s: first = first or when; text.append(f"L{n} {when[11:19]} {who}: {cut(s, k)}")
    if not where or not (where == project or where.startswith(project + "/")) or last < since: continue
    agent = f.split("/.")[-1].split("/")[0]
    name = f"{(first or '')[:16].replace(':', '').replace('/', '')}-{agent}-{(f.split('/')[-2] if agent == 'copilot' else os.path.basename(f)[:-6])[-20:]}{'-subagent' if 'subagents' in f else ''}.txt"
    open(f"{out}/{name}", "w").write(f"# {f}\n" + "\n".join(text) + "\n"); done.append((os.path.getsize(f), os.path.getsize(f"{out}/{name}")))
print(len(done), "sessions", sum(a for a, _ in done) // 1000, "KB to", sum(b for _, b in done) // 1000, "KB")
