"""Add up what the parts of make test-all wrote. Usage: total.py FOLDER PART...
Each part left its output in PART.log and its exit code in PART.exit. The last line has the counts, and the exit code is that of the worst part.
A part without a count is red, and so is a check that did not run: neither may pass in silence."""
import pathlib
import re
import sys


def last(pattern, text):
    found = list(re.finditer(pattern, text, re.M))
    return [int(number or 0) for number in found[-1].groups()] if found else None


def counts(text):
    """Passed, failed and not run, from the last lines that the three kinds of runner print."""
    if numbers := last(r"^(\d+) of (\d+) checks(?: of the viewer)? passed(?:, (\d+) skipped)?$", text):
        return numbers[0], numbers[1] - numbers[0], numbers[2]
    if crates := re.findall(r"^test result: .*?(\d+) passed; (\d+) failed; (\d+) ignored", text, re.M):
        return tuple(sum(map(int, column)) for column in zip(*crates))
    if numbers := last(r"^Ran (\d+) tests? in ", text):
        # A check with several subtests can fail more than once, so its name counts and not the number that unittest gives.
        failed = len(set(re.findall(r"^(?:FAIL|ERROR): (\w+)", text, re.M)))
        skipped = (last(r"^(?:OK|FAILED) \(.*?skipped=(\d+)", text) or [0])[0]
        return numbers[0] - failed - skipped, failed, skipped
    return None


def read(path):
    return path.read_text(errors="replace") if path.exists() else ""


folder, parts = pathlib.Path(sys.argv[1]), sys.argv[2:]
worst, total, silent = 0, [0, 0, 0], []
for part in parts:
    log, code = read(folder / f"{part}.log"), int(read(folder / f"{part}.exit") or 1)
    count = counts(log)
    if code or not count or not count[0] or count[1] or count[2]:
        worst = max(worst, code, 1)
        print(f"\n--- {part} ---\n{log.strip()}\n\nRED  ", end="")
    else:
        print("ok   ", end="")
    if count:
        total = [a + b for a, b in zip(total, count)]
        print(part + ": {} passed, {} failed, {} did not run".format(*count) + f", exit code {code}")
    else:
        silent.append(part)
        print(f"{part}: gave no count, exit code {code}")
print("test-all: {} passed, {} failed, {} did not run".format(*total) + (", and no count from " + ", ".join(silent) if silent else ""))
sys.exit(worst)
