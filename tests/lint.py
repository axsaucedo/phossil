"""Refuse the imports and calls that FORBIDDEN.md names. Prints one line for each. Usage: lint.py FOLDER"""
import ast
import pathlib
import re
import sys

ALLOWED = set("""argparse bisect collections dataclasses datetime functools glob hashlib heapq itertools json operator os pathlib re
shlex sys time typing zoneinfo friction""".split())
BARE = {"eval", "exec", "compile", "__import__"}
STARTS = re.compile(r"system|popen|exec.*|spawn.*|posix_spawn.*|fork.*")


def wrong(tree):
    # os can be imported under another name.
    names = {alias.asname or "os" for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names if alias.name.split(".")[0] == "os"}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from ((node, alias.name) for alias in node.names if alias.name.split(".")[0] not in ALLOWED)
        elif isinstance(node, ast.ImportFrom):
            if not node.level and node.module.split(".")[0] not in ALLOWED:
                yield node, node.module
            if node.module == "os":
                yield from ((node, "os." + alias.name) for alias in node.names if alias.name == "*" or STARTS.fullmatch(alias.name))
        elif isinstance(node, ast.Name) and node.id in BARE:
            yield node, node.id
        elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in names and STARTS.fullmatch(node.attr):
            yield node, "os." + node.attr


found = [(path, node.lineno, name) for path in sorted(pathlib.Path(sys.argv[1]).rglob("*.py")) for node, name in wrong(ast.parse(path.read_text()))]
for path, line, name in found:
    print(f"{path}:{line}: {name} is not allowed, see FORBIDDEN.md")
sys.exit(bool(found))
