"""Compare our count with ccusage on closed days of the real sessions.

Prints only equal or not, ratios and fixed names. No date, path, id, title or token total of the owner is printed.
Usage: live.py claude|codex|copilot DAYS
"""
import collections
import datetime
import glob
import json
import os
import subprocess
import sys
import tempfile

from fixtures import KEYS, ROOT, table

HOME = os.path.expanduser("~")
PROFILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../privacy/no-leak.sb")
ZERO = [0, 0, 0, 0]
agent, span = sys.argv[1], int(sys.argv[2])
today = datetime.date.today()
since = today - datetime.timedelta(days=span)
DAYS = [str(since + datetime.timedelta(days=n)) for n in range(span)]
notes = collections.Counter()


def records(pattern, *words):
    """Lines that hold one of the words, from files written since the first day."""
    start = datetime.datetime.combine(since, datetime.time()).timestamp()
    for path in sorted(glob.glob(os.path.join(HOME, pattern), recursive=True)):
        if os.path.getmtime(path) < start:
            continue
        with open(path, "rb") as handle:
            for line in handle:
                if any(word in line for word in words):
                    try:
                        yield path, json.loads(line)
                    except ValueError:
                        notes["lines that are not JSON"] += 1


def day(row):
    return str(datetime.datetime.fromisoformat(row["timestamp"]).astimezone().date())


def add(table_, when, use):
    table_[when] = [a + b for a, b in zip(table_[when], use)]


def null_field(value):
    names = ("id", "cwd", "model", "speed", "costUSD", "version", "sessionId", "requestId", "isApiErrorMessage",
             "cache_read_input_tokens", "cache_creation_input_tokens")
    if isinstance(value, dict):
        return any((v is None and k in names) or null_field(v) for k, v in value.items())
    return isinstance(value, list) and any(map(null_field, value))


def claude():
    answers = collections.defaultdict(list)
    for path, row in records(".claude/projects/**/*.jsonl", b'"usage":{'):
        message = row.get("message")
        usage = message.get("usage") if isinstance(message, dict) else None
        if not usage or day(row) not in DAYS and day(row) != str(since - datetime.timedelta(days=1)):
            continue
        split = usage.get("cache_creation")
        written = usage.get("cache_creation_input_tokens") or 0
        if split and sum(v for k, v in split.items() if k.startswith("ephemeral_")) != written:
            notes["records where the cache split differs from the total"] += 1
        use = [usage["input_tokens"], usage["output_tokens"], written, usage.get("cache_read_input_tokens") or 0]
        key = (message.get("id"), row.get("requestId"))
        if not key[1] and any(use):
            notes["records with tokens and no request id"] += 1
        if message.get("model") == "<synthetic>":
            notes["synthetic records" + (" with tokens" if any(use) else " with zero tokens")] += 1
        answers[key].append((use, day(row), "/subagents/" in path, null_field(row), path))
    results = {name: collections.defaultdict(lambda: ZERO) for name in ("largest", "first", "last", "every record")}
    helpers = collections.Counter()
    for rows in answers.values():
        # max keeps the first of equal records, as ccusage does.
        best = max(rows, key=lambda row: sum(row[0]))
        for name, picked in (("largest", [best]), ("first", rows[:1]), ("last", rows[-1:]), ("every record", rows)):
            for use, when, *_ in picked:
                add(results[name], when, use)
        notes["answers"] += 1
        notes["answers in more than one record"] += len(rows) > 1
        notes["answers whose records differ"] += any(row[0] != best[0] for row in rows)
        notes["answers whose last record is not the largest"] += sum(rows[-1][0]) < sum(best[0])
        notes["answers in more than one file"] += len({row[4] for row in rows}) > 1
        notes["answers with records on two days"] += len({row[1] for row in rows}) > 1
        notes["answers with tokens where every record holds a null ccusage rejects"] += any(best[0]) and all(row[3] for row in rows)
        helpers[best[1]] += best[2]
    notes["days with subagent answers"] = sum(helpers[d] > 0 for d in DAYS)
    return results


def codex_use(usage):
    cached, written = usage.get("cached_input_tokens") or 0, usage.get("cache_write_input_tokens") or 0
    return [usage["input_tokens"] - cached - written, usage["output_tokens"], written, cached]


def codex():
    results = {name: collections.defaultdict(lambda: ZERO) for name in ("changed totals", "changed totals and compactions", "every record")}
    before, parents, seen, waiting = {}, {}, set(), {}
    for path, row in records(".codex/*sessions/**/*.jsonl", b'"token_count"', b'"session_meta"', b'"token_usage_record"', b'"compacted"'):
        payload = row.get("payload") or {}
        if row.get("type") == "session_meta" and path not in parents:
            source = payload.get("source")
            spawn = ((source.get("subagent") or {}) if isinstance(source, dict) else {})
            spawn = spawn.get("thread_spawn") if isinstance(spawn, dict) else None
            parents[path] = payload.get("forked_from_id") or (spawn or {}).get("parent_thread_id")
            notes["sessions"] += 1
            notes["sessions with a parent"] += bool(parents[path])
        # A compaction made on the server has its own record and no token_count.
        if row.get("type") == "token_usage_record" and payload.get("usage"):
            waiting[path] = (payload.get("response_id"), day(row), codex_use(payload["usage"]))
        if row.get("type") == "compacted" and path in waiting and waiting[path][0] == payload.get("compaction_response_id"):
            _, when, use = waiting.pop(path)
            notes["compactions without a token_count"] += 1
            add(results["changed totals and compactions"], when, use)
        info = payload.get("info")
        if payload.get("type") != "token_count" or not info:
            continue
        last, total = info.get("last_token_usage"), info.get("total_token_usage")
        if not last:
            notes["counts without a last answer"] += 1
            continue
        use = codex_use(last)
        add(results["every record"], day(row), use)
        if before.get(path) == total:
            notes["records with an unchanged total"] += 1
            continue
        before[path] = total
        add(results["changed totals"], day(row), use)
        add(results["changed totals and compactions"], day(row), use)
        if path in waiting and waiting[path][2] == use:
            del waiting[path]
        key = (row["timestamp"], *use)
        notes["copies with the same time and tokens"] += key in seen
        seen.add(key)
    return results


def copilot():
    results = {name: collections.defaultdict(lambda: ZERO) for name in ("difference between closings", "every closing", "output of each answer", "telemetry", "closings plus telemetry")}
    models, before, opened, closed = set(), {}, collections.defaultdict(set), collections.Counter()
    for path, row in records(".copilot/session-state/*/events.jsonl", b'"session.shutdown"', b'"assistant.message"'):
        data = row.get("data") or {}
        if row.get("type") == "assistant.message":
            opened[path].add(day(row))
            add(results["output of each answer"], day(row), [0, data.get("outputTokens") or 0, 0, 0])
            notes["answers"] += 1
            notes["answers with output tokens"] += "outputTokens" in data
        if row.get("type") != "session.shutdown":
            continue
        closed[path] += 1
        for model, metrics in (data.get("modelMetrics") or {}).items():
            usage = metrics.get("usage") or {}
            read, written = usage.get("cacheReadTokens") or 0, usage.get("cacheWriteTokens") or 0
            use = [max(0, usage.get("inputTokens", 0) - read - written), usage.get("outputTokens", 0), written, read]
            old = before.get((path, model), ZERO)
            notes["closings where a total went down"] += any(a < b for a, b in zip(use, old))
            add(results["every closing"], day(row), use)
            for name in ("difference between closings", "closings plus telemetry"):
                add(results[name], day(row), [max(0, a - b) for a, b in zip(use, old)])
            before[path, model] = use
            models.add(model)
    notes["sessions with answers"] = len(opened)
    notes["sessions with answers and no closing"] = sum(not closed[path] for path in opened)
    notes["sessions closed more than once"] = sum(n > 1 for n in closed.values())
    notes["sessions with answers on two days or more"] = sum(len(days) > 1 for days in opened.values())
    calls = collections.Counter()
    for path, row in records(".copilot/otel/**/*.jsonl", b'"gen_ai.usage.input_tokens"'):
        facts = row.get("attributes") or {}
        if row.get("type") != "span" or facts.get("gen_ai.operation.name") != "chat" or not row.get("endTime"):
            notes["telemetry rows that are not a finished chat span"] += 1
            continue
        read = int(facts.get("gen_ai.usage.cache_read.input_tokens") or 0)
        written = int(facts.get("gen_ai.usage.cache_write.input_tokens") or facts.get("gen_ai.usage.cache_creation.input_tokens") or 0)
        use = [max(0, int(facts["gen_ai.usage.input_tokens"]) - read - written), int(facts.get("gen_ai.usage.output_tokens") or 0), written, read]
        when = str(datetime.datetime.fromtimestamp(row["endTime"][0]).date())
        call = (row.get("traceId"), row.get("spanId"))
        add(results["telemetry"], when, use)
        add(results["closings plus telemetry"], when, use)
        told = str(facts.get("gen_ai.conversation.id") or "")
        known = os.path.isdir(os.path.join(HOME, ".copilot/session-state", told)) if told else False
        notes["telemetry calls with a known session" if known else "telemetry calls without a known session"] += 1
        notes["telemetry calls whose model is in a closing" if (facts.get("gen_ai.request.model") in models or facts.get("gen_ai.response.model") in models) else "telemetry calls whose model is in no closing"] += 1
        calls[call] += 1
    notes["telemetry calls"] = len(calls)
    notes["telemetry calls written more than once"] = sum(n > 1 for n in calls.values())
    return results


folders = [os.path.realpath(os.path.join(HOME, name)) for name in (".claude", ".codex", ".copilot")]


def ccusage(copilot_home):
    command = ["sandbox-exec", "-f", PROFILE]
    for name, folder in zip(("CLAUDE", "CODEX", "COPILOT"), folders):
        command += ["-D", f"{name}={folder}"]
    command += ["ccusage", agent, "daily", "--json", "--offline", "--since", DAYS[0].replace("-", ""), "--until", DAYS[-1].replace("-", "")]
    environment = dict(os.environ, CLAUDE_CONFIG_DIR=folders[0], CODEX_HOME=folders[1], COPILOT_HOME=copilot_home)
    done = subprocess.run(command, env=environment, capture_output=True, text=True)
    if done.returncode:
        sys.exit("ccusage failed")
    return table(json.loads(done.stdout))


def compare(ours, theirs):
    used = [d for d in DAYS if d in theirs or any(any(rows.get(d, ZERO)) for rows in ours.values())]
    print("days with use:", len(used))
    for name, rows in ours.items():
        pairs = [(rows.get(d, ZERO), theirs.get(d, ZERO)) for d in used]
        print(f"rule '{name}': equal on {sum(a == b for a, b in pairs)} of {len(used)} days")
        for key, column in zip(KEYS, range(4)):
            ratios = sorted(a[column] / b[column] for a, b in pairs if b[column] and a[column] != b[column])
            only = sum(a[column] > 0 and not b[column] for a, b in pairs)
            if ratios or only:
                print(f"  {key}: ours/ccusage from {min(ratios, default=0):.4f} to {max(ratios, default=0):.4f} on {len(ratios)} unequal days, only ours on {only}")


ours = {"claude": claude, "codex": codex, "copilot": copilot}[agent]()
print("==", agent)
compare(ours, ccusage(folders[2]))
if agent == "copilot":
    # ccusage merges two sources. A folder with a link to only one of them shows each alone.
    for source in ("session-state", "otel"):
        with tempfile.TemporaryDirectory(dir=ROOT / "tmp") as home:
            os.symlink(os.path.join(folders[2], source), os.path.join(home, source))
            print("== copilot, ccusage given only", source)
            compare(ours, ccusage(home))
for name, count in notes.items():
    print(f"{name}: {count}")
