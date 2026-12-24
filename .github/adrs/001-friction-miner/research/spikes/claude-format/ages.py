"""Are old session files deleted or rewritten? Question i. Reads every file's dates and first time, not its content."""
import json
import os
import re
import time
from collections import Counter
from datetime import datetime

from common import ROOT, show

SETTINGS = os.path.expanduser("~/.claude/settings.json")
n = Counter()
months, late = Counter(), Counter()
oldest = None
first_time = re.compile(rb'"timestamp":"(\d{4}-\d\d-\d\dT[\d:.]+Z)"')


def unix(raw):
    return datetime.fromisoformat(raw.decode().replace("Z", "+00:00")).timestamp()


for folder, _, names in os.walk(ROOT):
    for name in names:
        if not name.endswith(".jsonl"):
            continue
        path = os.path.join(folder, name)
        st = os.stat(path)
        with open(path, "rb") as f:
            head = first_time.search(f.read(200_000))
            f.seek(max(0, st.st_size - 200_000))
            tail = first_time.findall(f.read())
        n["files"] += 1
        if not head or not tail:
            n["no time in the first or last 200 kB"] += 1
            continue
        start, end = unix(head.group(1)), max(unix(t) for t in tail)
        oldest = min(oldest or start, start)
        months[time.strftime("%Y-%m", time.localtime(start))] += 1
        n["created more than a day after its first record (copied, forked or restored)"] += st.st_birthtime - start > 86400
        n["changed more than an hour after its last record"] += st.st_mtime - end > 3600
        n["changed more than a day after its last record"] += st.st_mtime - end > 86400
        if st.st_mtime - end > 86400:
            late[time.strftime("%Y-%m-%d", time.localtime(st.st_mtime))] += 1
show("files", n)
print("\nage of the oldest first record, days:", round((time.time() - oldest) / 86400))
print("files by month of first record:")
for month, k in sorted(months.items()):
    print(f"  {k:>6}  {month}")
print("days on which late changes fell:", len(late), "| most on one day:", max(late.values(), default=0))
with open(SETTINGS) as f:
    keep = json.load(f).get("cleanupPeriodDays")
print("cleanupPeriodDays in the user settings:", keep if keep is None or isinstance(keep, int) else "set, not a number")
