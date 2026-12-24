"""One answer can be several records and hold several calls. Question h."""
from collections import Counter, defaultdict

from common import blocks, files, records, show

PARTS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
answers = {}
where = defaultdict(set)
n = Counter()
naive = Counter()
seen = set()
for path, _, _ in files():
    for rec in records(path):
        if rec.get("type") != "assistant":
            continue
        msg = rec["message"]
        n["assistant records"] += 1
        n["records written by the program itself (model <synthetic>)"] += msg.get("model") == "<synthetic>"
        use = msg.get("usage") or {}
        now = [use.get(p) or 0 for p in PARTS]
        naive.update(dict(zip(PARTS, now)))
        key = msg.get("id")
        where[key].add(path)
        if rec["uuid"] in seen:
            continue
        seen.add(rec["uuid"])
        a = answers.setdefault(key, {"use": now, "records": 0, "calls": set(), "ids": set()})
        n["answers whose records do not all carry the same usage"] += a["use"] != now and "changed" not in a
        if a["use"] != now:
            a["changed"] = True
        # The largest value wins, since a record written early can hold a partial output count.
        a["use"] = [max(x, y) for x, y in zip(a["use"], now)]
        a["records"] += 1
        a["ids"].add(rec.get("requestId"))
        a["calls"] |= {b.get("id") for b in blocks(rec) if b.get("type") == "tool_use"}
n["answers (distinct message.id)"] = len(answers)
n["answers with more than one requestId"] = sum(len(a["ids"]) > 1 for a in answers.values())
n["answers present in more than one file"] = sum(len(p) > 1 for p in where.values())
show("records and answers", n)
show("records per answer", Counter(min(a["records"], 6) for a in answers.values()))
show("calls per answer (6 means 6 or more)", Counter(min(len(a["calls"]), 6) for a in answers.values()))
print("\ntokens              every record      each answer once   ratio   in answers with a call")
for i, part in enumerate(PARTS):
    once = sum(a["use"][i] for a in answers.values())
    with_call = sum(a["use"][i] for a in answers.values() if a["calls"])
    print(f"{part:28} {naive[part]:>15,} {once:>15,} {naive[part] / max(once, 1):5.2f} {100 * with_call / max(once, 1):5.1f}%")
# The rule: each call gets an equal part of its answer, and an answer without a call goes to "no call". Whole numbers, so nothing is lost.
shares = Counter()
for a in answers.values():
    ids = sorted(a["calls"]) or ["no call"]
    for i, part in enumerate(PARTS):
        each, rest = divmod(a["use"][i], len(ids))
        for k, cid in enumerate(ids):
            shares[cid] += each + (k < rest)
print("\nshares add up to the total:", sum(shares.values()) == sum(sum(a["use"]) for a in answers.values()))
