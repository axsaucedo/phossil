"""How calls, failures, refusals and subagents are linked and marked. Questions a, b, c and g."""
import json
import os
import re
from collections import Counter, defaultdict

from common import blocks, files, records, show, text_of, tool_name, version_of

KINDS = set("""automode-blocked automode-parsing-error automode-unavailable permission-rule user-rejected cancelled
interrupted""".split())
# Who refused, read from the text the program itself writes. Order matters.
REFUSED = [(name, re.compile(rx, re.I)) for name, rx in [
    ("text: owner", r"^\W*the user doesn't want to (proceed with this tool use|take this action)"),
    ("text: classifier", r"^.{0,80}(denied by the claude code auto mode classifier|auto mode classifier judged)"),
    ("text: classifier down", r"^.{0,200}(auto mode (cannot|can't|could not) determine|classifier .{0,40}unavailable)"),
    ("text: hook", r"^.{0,40}hook pretooluse|^pretooluse:.{0,80}hook"),
    ("text: rule", r"^permission (to use|for this) .{0,200}denied|^.{0,200}haven't granted it yet|^.{0,200}requires approval"),
    ("text: cancelled", r"^\W*(cancelled: parallel tool call|request interrupted|tool call (skipped|interrupted|did not))"),
]]
# The cause key is tool + the first category that matches. The bare exit code comes last, since nearly all shell failures have one.
CAUSES = [(name, re.compile(rx, re.I | re.M)) for name, rx in [
    ("not run", r"\A\W*(tool_use_error>)?\s*(this call has not run|this code was not run)"),
    ("blocked by the program", r"\A\W*(tool_use_error>)?\s*blocked"),
    ("bad call", r"inputvalidationerror|no such tool available|is not available: |unknown skill"),
    ("edit mismatch", r"string to replace not found|found \d+ matches of the string|has been modified since|has not been read yet|no changes to make"),
    ("too large", r"exceeds maximum allowed|too large to|maximum buffer|argument list too long"),
    ("timeout", r"timed? ?out\b|deadline exceeded|^exit code (124|143)\b"),
    ("syntax", r"syntaxerror|syntax error|parse error|unexpected token|unmatched|bad substitution|unrecognized (option|argument)|unknown (option|flag|command)|invalid option|^usage:"),
    ("permission", r"permission denied|operation not permitted|eacces|unauthorized|forbidden|\b40[13]\b|not authenticated"),
    ("network", r"connection (refused|reset|error)|econnrefused|could not resolve|network is unreachable|\b(429|50[234])\b"),
    ("not found", r"no such file|not found|does not exist|no matches found|enoent|cannot find|\b404\b|modulenotfounderror|no module named"),
    ("check failed", r"assertionerror|\b\d+ (failed|failures?)\b|\bFAIL(ED)?\b|make: \*\*\*|error\[e\d+\]"),
    ("exception", r"traceback \(most recent call last\)|panicked at|uncaught"),
    ("exit code", r"^exit code \d+"),
]]
META = set("agentType description toolUseId worktreePath parentAgentId spawnDepth model name isFork taskKind worktreeBranch".split())


def main():
    n = Counter()
    seen, calls, results, agents, versions = set(), {}, {}, {}, set()
    meta_keys, denial, denial_versions = Counter(), Counter(), defaultdict(set)
    order_bad = 0
    launched = {}
    for path, session, sub in files():
        n["files"] += 1
        n["subagent files"] += sub
        if sub:
            agent = os.path.basename(path)[6:-6]
            agents[agent] = path
            n["subagent files directly under subagents/"] += os.path.basename(os.path.dirname(path)) == "subagents"
            meta = path[:-6] + ".meta.json"
            if os.path.exists(meta):
                n["subagent files with a .meta.json"] += 1
                with open(meta) as f:
                    data = json.load(f)
                meta_keys.update(data.keys())
                launched[agent] = data.get("toolUseId")
        last = ""
        cwds = set()
        for rec in records(path):
            if rec.get("type") not in ("user", "assistant"):
                continue
            versions.add(version_of(rec))
            n["user and assistant records"] += 1
            cwds.add(rec.get("cwd"))
            n["records without a timestamp"] += not rec.get("timestamp")
            order_bad += (rec.get("timestamp") or "") < last
            last = rec.get("timestamp") or last
            if sub:
                n["subagent records whose sessionId is the parent folder"] += rec.get("sessionId") == session
            if rec.get("uuid") in seen:
                n["records whose uuid was already seen in another place"] += 1
                n["repeated records with forkedFrom"] += "forkedFrom" in rec
                continue
            seen.add(rec.get("uuid"))
            n["first-seen records with forkedFrom"] += "forkedFrom" in rec
            for b in blocks(rec):
                if b.get("type") == "tool_use":
                    n["call id seen twice"] += b.get("id") in calls
                    # A call made inside a REPL script is written as its own record, with model <synthetic> and no tokens.
                    n["calls made inside another call"] += rec["message"].get("model") == "<synthetic>"
                    n["inner calls whose ranByToolUseId is a known call"] += rec.get("ranByToolUseId") in calls
                    calls[b.get("id")] = (tool_name(b.get("name")), rec)
                elif b.get("type") == "tool_result":
                    n["result for one call seen twice"] += b.get("tool_use_id") in results
                    results[b.get("tool_use_id")] = (b.get("is_error"), text_of(b.get("content")), rec)
        n["files whose cwd changes"] += len(cwds) > 1
    print("versions seen:", len(versions - {None}))
    show("structure", n)
    print("\nrecords with an earlier time than the line before:", order_bad)
    show("keys of .meta.json", meta_keys, META)
    print("distinct subagents:", len(agents))
    print("subagents whose .meta.json toolUseId is a known call:", sum(t in calls for t in launched.values()))
    by_result = {r[2]["toolUseResult"].get("agentId") for r in results.values() if isinstance(r[2].get("toolUseResult"), dict)}
    print("subagents named by toolUseResult.agentId of a call:", len(by_result & set(agents)))
    print("subagents reached by either:", sum(a in by_result or launched.get(a) in calls for a in agents))

    print("\ncalls:", len(calls), "| with a result:", len(calls.keys() & results.keys()), "| result without a call:", len(results.keys() - calls.keys()))
    flag, causes, by_tool, quiet, two, multi = (Counter() for _ in range(6))
    for cid, (err, text, rec) in results.items():
        tool = calls[cid][0] if cid in calls else "other"
        kind = rec.get("toolDenialKind")
        said = next((name for name, rx in REFUSED if rx.search(text[:400])), None)
        flag[f"is_error {err}"] += 1
        if kind or (said and err):
            denial[f"{kind if kind in KINDS or kind is None else 'other'} | {said} | is_error {err}"] += 1
            denial_versions["with field" if kind else "text only"].add(version_of(rec))
            continue
        res = rec.get("toolUseResult")
        if not err:
            quiet["text starts with Exit code"] += text.startswith("Exit code")
            quiet["text starts with Error or tool_use_error"] += bool(re.match(r"(<tool_use_error>|Error:)", text))
            if isinstance(res, dict):
                quiet["interrupted is true"] += res.get("interrupted") is True
                quiet["web answer with code 400 or more"] += isinstance(res.get("code"), int) and res["code"] >= 400
                quiet["success is false"] += res.get("success") is False
                quiet["has returnCodeInterpretation"] += bool(res.get("returnCodeInterpretation"))
                quiet["shell output has a line that reads as an error"] += tool == "Bash" and bool(
                    re.search(r"^(traceback \(most|error[:\[]|fatal: |.{0,60}command not found|.{0,80}no such file or directory)", text, re.I | re.M))
            continue
        by_tool[tool] += 1
        hits = [name for name, rx in CAUSES if rx.search(text[:4000])]
        first = hits[0] if hits else "other"
        causes[first] += 1
        two[f"{tool}: {first}"] += 1
        multi[len([h for h in hits if h != "exit code"])] += 1
    show("error flag on results", flag)
    show("refused or cancelled: field | text | flag", denial)
    print("  versions:", {k: len(v - {None}) for k, v in denial_versions.items()})
    show("not flagged, but may be a failure", quiet)
    total = sum(causes.values())
    print(f"\nfailures without refusals: {total}")
    for name, k in causes.most_common():
        print(f"  {k:>6} {100 * k / total:5.1f}%  {name}")
    show("failures per tool", by_tool)
    show("ten most common cause keys", Counter(dict(two.most_common(10))))
    show("failures by how many categories match, exit code aside", multi)


if __name__ == "__main__":
    main()
