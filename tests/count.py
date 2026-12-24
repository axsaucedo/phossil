"""Commits by what they change: the product, its checks, or records. A commit counts in each kind it touches."""
import collections
import subprocess

log = subprocess.run(["git", "log", "--no-merges", "--name-only", "--format=%x00"], capture_output=True, text=True, check=True).stdout
count = collections.Counter()
for commit in log.split("\0")[1:]:
    kinds = {"product" if path in ("Makefile", "friction.sb") or path.startswith("src/") else "checks" if path.startswith(("tests/", "holdout/")) else "records"
             for path in commit.split("\n") if path}
    count.update(kinds)
for kind in ("product", "checks", "records"):
    print(f"{kind:8} {count[kind]}")
