"""Runs the holdout checks, all or the ones named, and counts them by source of truth and by intent."""
import sys
import unittest

from checks import Checks
from ordinary import Ordinary
from recorded import Recorded


def main(wanted):
    suite, marks, names = unittest.TestSuite(), [], []
    for kind in (Checks, Ordinary, Recorded):
        for name in unittest.defaultTestLoader.getTestCaseNames(kind):
            if not wanted or name in wanted:
                suite.addTest(kind(name))
                marks.append(getattr(kind, name))
                names.append(name)
    if set(wanted) - set(names):
        sys.exit("no such check: " + ", ".join(sorted(set(wanted) - set(names))))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    print("source of truth:", ", ".join("%s %d" % (label, sum(mark.label == label for mark in marks)) for label in ("program", "data", "os", "ours")))
    print("checks per intent:", ", ".join("%d: %d" % (n, sum(n in mark.intents for mark in marks)) for n in range(1, 13)))
    return not result.wasSuccessful()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
