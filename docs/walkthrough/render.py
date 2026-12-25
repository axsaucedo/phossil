"""Runs each command of WALKTHROUGH.md in a pseudo-terminal and turns what it prints into an SVG: render.py [name ...]"""
import fcntl
import html
import os
import pathlib
import pty
import re
import struct
import subprocess
import sys
import termios
import unicodedata

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ROWS, FONT, WIDE, HIGH = 50, 13, 7.8, 18
GROUND, INK = "#140a1f", "#e6dff0"
# The checkout that the walkthrough names, so that its commands and its pictures agree, also when this runs in a worktree.
AT = "friction-miner"
SPAN = f"--home {AT}/tmp/demo --since 2026-12-07 --until 2026-12-20"
# name: (columns, command)
PICTURES = {
    "01-report": (150, f'make -C {AT} run ARGS="report {SPAN}"'),
    "02-show-text": (110, f'make -C {AT} run ARGS="show f9109648 --text {SPAN}"'),
    "03-corrected": (132, f'make -C {AT} run ARGS="groups --signal corrected {SPAN}"'),
    "04-corrected-text": (110, f'make -C {AT} run ARGS="show 65fcd4b4 --text {SPAN}"'),
    "05-compare": (110, f'make -C {AT} run ARGS="compare --home {AT}/tmp/demo --before 2026-12-07..2026-12-13 --after 2026-12-14..2026-12-20"'),
    "06-waiting": (90, f'make -C {AT} run ARGS="waiting {SPAN}"'),
    "07-streak": (132, f'make -C {AT} run ARGS="groups --signal streak {SPAN}"'),
    "08-refusals": (90, f'make -C {AT} run ARGS="refusals {SPAN}"'),
    "09-calls": (120, f'make -C {AT} run ARGS="calls {SPAN}"'),
    "10-sessions": (100, f'make -C {AT} run ARGS="sessions {SPAN}"'),
    "11-tokens": (90, f'make -C {AT} run ARGS="tokens --agent claude {SPAN}"'),
    "12-ccusage": (120, f'CLAUDE_CONFIG_DIR={AT}/tmp/demo/.claude /usr/bin/sandbox-exec -f {AT}/friction.sb ~/.local/bin/ccusage claude daily --offline --since 20261207 --until 20261220'),
    "13-narrow": (132, f'make -C {AT} run ARGS="groups --agent codex --project lighthouse {SPAN}"'),
    "14-json": (100, f"make -C {AT} run ARGS=\"groups --json {SPAN}\" | /usr/bin/jq -c '.rows[] | [.id, .target, .sessions]'"),
    "15-secret": (110, f'/usr/bin/grep -c made-up- {AT}/tmp/demo/.claude/projects/-work-bakery/c40bake.jsonl; make -C {AT} run ARGS="show a0d32ee8 {SPAN}"; make -C {AT} run ARGS="report --json {SPAN}" | /usr/bin/grep -c made-up-'),
    "16-sandbox": (110, f"/usr/bin/sandbox-exec -f {AT}/friction.sb /usr/bin/touch {AT}/tmp/leak; /usr/bin/sandbox-exec -f {AT}/friction.sb /usr/bin/curl -sS https://example.com; /usr/bin/curl -sS -o {AT}/tmp/page -w '%{{http_code}}\\n' https://example.com"),
    "17-test": (110, f"make -C {AT} test"),
}
BASE = ["#2b1d3a", "#ff6b81", "#7fdb9a", "#f5c76b", "#7aa2ff", "#d48cff", "#6fd6e0", INK]
SGR = re.compile(r"\x1b\[([\d;]*)m|\x1b(?:\[[\d;?]*[A-Za-z]|\][^\x07]*\x07|.)")


def run(command, columns):
    """What the command prints into a terminal of this size."""
    ours, theirs = pty.openpty()
    fcntl.ioctl(theirs, termios.TIOCSWINSZ, struct.pack("HHHH", ROWS, columns, 0, 0))
    child = subprocess.Popen(["/bin/sh", "-c", command], cwd=ROOT, stdin=subprocess.DEVNULL, stdout=theirs, stderr=theirs, env={**os.environ, "TERM": "xterm-256color", "TZ": "UTC", "COLUMNS": str(columns)})
    os.close(theirs)
    said = b""
    while True:
        try:
            more = os.read(ours, 65536)
        except OSError:  # the way macOS and Linux tell that the other end is closed
            break
        if not more:
            break
        said += more
    child.wait()
    return said.decode(errors="replace")


def colour(codes, now):
    codes = [int(code or 0) for code in codes.split(";")]
    while codes:
        code = codes.pop(0)
        if code == 0:
            now = INK
        elif 30 <= code <= 37 or 90 <= code <= 97:
            now = BASE[code % 10]
        elif code == 38 and codes[:1] == [2]:
            now, codes = "#%02x%02x%02x" % tuple(codes[1:4]), codes[4:]
        elif code == 38 and codes[:1] == [5]:
            number, codes = codes[1], codes[2:]
            if number < 16:
                now = BASE[number % 8]
            elif number < 232:
                now = "#%02x%02x%02x" % tuple(level and 55 + 40 * level for level in ((number - 16) // 36, (number - 16) // 6 % 6, (number - 16) % 6))
            else:
                now = "#" + 3 * ("%02x" % (8 + 10 * (number - 232)))
        elif code == 39:
            now = INK
    return now


def cells(said, columns):
    """Lines of (letter, colour), wrapped as a terminal wraps them."""
    lines, now, at = [[]], INK, 0  # at: the column of the cursor
    for part in re.finditer(SGR.pattern + r"|(.)", said, re.S):
        if part[1] is not None:
            now = colour(part[1], now)
        elif re.fullmatch(r"\x1b\[[02]?K", part[0]):  # a spinner clears its line and writes over it
            del lines[-1][0 if "2" in part[0] else at:]
        elif part[2] == "\r":
            at = 0
        elif part[2] == "\n":
            lines.append([])
        elif part[2]:
            if at >= columns:
                lines.append([])
                at = 0
            wide = unicodedata.east_asian_width(part[2]) in "WF"
            lines[-1] += [(" ", now)] * (at - len(lines[-1]))
            lines[-1][at:at + 1 + wide] = [(part[2], now)] + [("", now)] * wide
            at += 1 + wide
    while lines and not lines[-1]:
        lines.pop()
    return lines


def picture(lines, columns, title):
    wide, high = columns * WIDE + 32, len(lines) * HIGH + 28
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{wide:.0f}" height="{high}" viewBox="0 0 {wide:.0f} {high}" font-family="ui-monospace, Menlo, monospace" font-size="{FONT}">',
           f"<title>{html.escape(title)}</title>", f'<rect width="100%" height="100%" rx="8" fill="{GROUND}"/>']
    for row, line in enumerate(lines):
        start = 0
        while start < len(line):
            end = start
            while end < len(line) and line[end][1] == line[start][1]:
                end += 1
            text = "".join(letter for letter, _ in line[start:end])
            if text.strip():
                # Every run is held to its cells, whatever font the reader has.
                out.append(f'<text x="{16 + start * WIDE:.1f}" y="{14 + row * HIGH + 13}" textLength="{(end - start) * WIDE:.1f}" xml:space="preserve" fill="{line[start][1]}">{html.escape(text)}</text>')
            start = end
    return "\n".join([*out, "</svg>\n"])


for name in sys.argv[1:] or PICTURES:
    columns, command = PICTURES[name]
    lines = cells(run(command, columns), columns)
    (HERE / f"{name}.svg").write_text(picture(lines, columns, command))
    print(f"{name}: {len(lines)} lines of {columns} columns")
