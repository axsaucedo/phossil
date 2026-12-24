"""Runs every check here and counts them by where the expected answer comes from (ADR-002)."""
import collections
import pathlib
import sys
import unittest

LABELS = ("program", "data", "os", "ours")


def checks(suite):
    for item in suite:
        yield from checks(item) if isinstance(item, unittest.TestSuite) else [item]


# Not a search from the root: tests/keys holds test files that are data.
suite = unittest.defaultTestLoader.discover(str(pathlib.Path(__file__).parent), pattern="test_*.py")
labels = [getattr(getattr(check, check._testMethodName), "source", None) for check in checks(suite)]
result = unittest.TextTestRunner(verbosity=2 if "-v" in sys.argv else 1).run(suite)
count = collections.Counter(labels)
print("checks by source of the expected answer:", ", ".join(f"{name} {count[name]}" for name in LABELS))
if set(labels) - set(LABELS):
    sys.exit("a check has no label, or the checks could not be loaded")
sys.exit(not result.wasSuccessful())
