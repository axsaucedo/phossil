"""Runs every check here and counts them by where the expected answer comes from (ADR-002)."""
import collections
import concurrent.futures
import pathlib
import sys
import unittest

LABELS = ("program", "data", "os", "ours")


def checks(suite):
    for item in suite:
        yield from checks(item) if isinstance(item, unittest.TestSuite) else [item]


# Not a search from the root: tests/keys holds test files that are data.
suite = unittest.defaultTestLoader.discover(str(pathlib.Path(__file__).parent), pattern="test_*.py")
every = list(checks(suite))
labels = [getattr(getattr(check, check._testMethodName), "source", None) for check in every]


def run(check):
    result = unittest.TestResult()
    check.run(result)
    # A skipped check did not pass.
    wrong = result.failures + result.errors + result.skipped
    print("FAIL" if wrong else "ok  ", check.id(), *("\n" + text for _, text in wrong), flush=True) if wrong or "-v" in sys.argv else None
    return not wrong


# A check mostly waits for the programs it starts. Two at once, since others share the machine.
with concurrent.futures.ThreadPoolExecutor(2) as pool:
    passed = sum(pool.map(run, every))
print(f"{passed} of {len(every)} checks passed")
count = collections.Counter(labels)
print("checks by source of the expected answer:", ", ".join(f"{name} {count[name]}" for name in LABELS))
if set(labels) - set(LABELS):
    sys.exit("a check has no label, or the checks could not be loaded")
sys.exit(passed != len(every))
