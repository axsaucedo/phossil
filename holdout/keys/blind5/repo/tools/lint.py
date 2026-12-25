"""Long lines, tabs and trailing blanks."""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

bad = 0
for path in sorted([*ROOT.glob("src/**/*.py"), *ROOT.glob("tests/*.py"), *ROOT.glob("tools/*.py")]):
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if len(line) > 120 or "\t" in line or line != line.rstrip():
            print(f"{path.relative_to(ROOT)}:{number}: too long, a tab or a trailing blank")
            bad += 1
print(f"lint: {bad} to fix")
sys.exit(bad > 0)
