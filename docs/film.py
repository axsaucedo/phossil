"""Draws the films of the README from the real program: python3 docs/film.py, after make build and make try-demo.

film.svg: the viewer is started on a pseudo-terminal, on the made-up sessions of docs/guide/demo.py, the keys of a short story are typed,
and every screen is kept with a label of what happens. film-commands.svg: three commands are run and what they print is kept.
Each is one SVG whose frames are shown one after the other by <animate>, with no JavaScript. So a film cannot show what the program does not do."""
import html, os, pathlib, re, shutil, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent; ROOT = HERE.parent; sys.path.insert(0, str(ROOT / "viewer/checks")); sys.dont_write_bytecode = True
from pane import Pane

PROGRAM = ROOT / "viewer/target/release/sessions"; WORK = ROOT / "tmp/film"
# The made-up sessions, an index of its own, and an empty home folder, so that nothing of the person who draws the film can show.
FOLDERS = ["--home", str(ROOT / "tmp/guide/home"), "--index", str(WORK / "index.db"), "--no-ph"]; ENV = {"HOME": str(WORK / "home")}
W, H, SIZE = 7.8, 18, 13
PAGE, SCREEN, INK, DIM, PINK = "#1e1430", "#0c0c10", "#e6e6e6", "#b0b0ba", "#ff5e87"
# What is typed, what the label says, what must stand on the screen before the picture is kept, and how long it is shown.
STORY = [("eslint", "search all that was said, run and printed", "5 sessions", 1.6), ("\r", "read the session, at the place that was found", "esc back", 3.0),
         ("\x1b", "back to the list", "5 sessions", 0.8), ("\x1b", "all sessions again", "16 sessions", 0.8),
         ("\t", "insights: when you work, what fails, what waits", "what fails most", 3.0), ("\t", "usage: tokens at list prices", "dollars a day", 3.0)]
NAMES = {"\r": "Enter", "\x1b": "Esc", "\t": "Tab"}
COMMANDS = [("write 16 made-up sessions of three agents", "make try-demo"), ("where did make lint fail?", "make try ARGS='find \"make lint\" is:failed --limit 3'"),
            ("the same for a script or an agent", "make try ARGS='find \"make lint\" is:failed --limit 1 --json' | jq -c '.sessions[0] | {id, project, failed, line: .found.line, list_price}'"),
            ("all that one call printed", "make try ARGS='show cefe --call 9'"), ("tokens by model and project", "make try ARGS='usage d:7'")]


def style(codes):
    """Each colour change of the program says everything anew: bold or not, the ink, and the ground or none."""
    ink = re.search(r"38;2;(\d+);(\d+);(\d+)", codes); ground = re.search(r"48;2;(\d+);(\d+);(\d+)", codes); hexa = lambda m: "#%02x%02x%02x" % tuple(map(int, m.groups()))
    return hexa(ink) if ink else INK, hexa(ground) if ground else None, codes.startswith("1")


def row(cells, y, width):
    """One line of the screen: grounds first, then each run of one colour, held to its cells whatever font the reader has."""
    line = [(cells[y, x][0], style(cells[y, x][1])) if (y, x) in cells else (" ", (INK, None, False)) for x in range(1, width + 1)]
    out, start = [], 0
    while start < width:
        end = start
        while end < width and line[end][1] == line[start][1]: end += 1
        text = "".join(c for c, _ in line[start:end]); ink, ground, bold = line[start][1]
        if ground: out.append('<rect x="%.1f" y="0" width="%.1f" height="%d" fill="%s"/>' % (start * W, (end - start) * W, H, ground))
        if text.strip(): out.append('<text x="%.1f" y="13" textLength="%.1f" xml:space="preserve" fill="%s"%s>%s</text>' % (start * W, (end - start) * W, ink, ' font-weight="bold"' if bold else "", html.escape(text)))
        start = end
    return "".join(out)


def save(name, width, height, shots):
    """shots: (rows as SVG, typed, label, seconds). A row that stays the same is kept once, which makes the file small."""
    ids, total, at, out = {}, sum(s[3] for s in shots), 0, []
    frames = [[ids.setdefault(r, len(ids)) for r in rows] for rows, *_ in shots]
    out.append("<defs>%s</defs>" % "".join('<g id="r%d">%s</g>' % (n, r) for r, n in ids.items()))
    out.append('<rect x="12" y="10" width="%.0f" height="%d" rx="4" fill="%s"/>' % (width * W + 8, height * H + 4, SCREEN))
    for n, (frame, (_, typed, label, seconds)) in enumerate(zip(frames, shots)):
        a, b = at / total, (at + seconds) / total; at += seconds; last = n == len(shots) - 1
        values, times = ("visible;hidden", "0;%.4f" % b) if n == 0 else ("hidden;visible", "0;%.4f" % a) if last else ("hidden;visible;hidden", "0;%.4f;%.4f" % (a, b))
        # Without animation the last screen stays.
        out.append('<g visibility="%s"><animate attributeName="visibility" values="%s" keyTimes="%s" dur="%.2fs" calcMode="discrete" repeatCount="indefinite"/>' % ("visible" if last else "hidden", values, times, total))
        out.append("".join('<use href="#r%d" x="16" y="%d"/>' % (i, 12 + y * H) for y, i in enumerate(frame)))
        out.append('<text x="16" y="%d" fill="%s">%s</text><text x="%.0f" y="%d" fill="%s" text-anchor="end">%s</text></g>' % (height * H + 38, PINK, html.escape(typed), width * W + 16, height * H + 38, DIM, html.escape(label)))
    w, h = width * W + 32, height * H + 54
    (HERE / name).write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %.0f %d" width="%.0f" height="%d" font-family="ui-monospace, Menlo, monospace" font-size="%d">'
                             '<rect width="%.0f" height="%d" fill="%s"/>%s</svg>\n' % (w, h, w, h, SIZE, w, h, PAGE, "".join(out)))
    print("%s: %d pictures, %d different lines, %.0f seconds" % (name, len(shots), len(ids), total))


def viewer(name, size=(110, 38)):
    pane = Pane([str(PROGRAM), *FOLDERS], size, env=ENV); shots = []
    keep = lambda typed, label, seconds: shots.append(([row(pane.cells, y, size[0]) for y in range(1, size[1] + 1)], typed, label, seconds))
    pane.until("16 sessions").settle(1); keep("", "every session of Claude Code, Codex and Copilot", 2.0)
    for keys, label, wanted, seconds in STORY:
        typed = ""
        for key in keys if keys not in NAMES else [keys]:
            pane.key(key); pane.settle(0.4); typed += NAMES.get(key, key); keep(typed, label, 0.25)
        pane.until(wanted).settle(0.6); shots.pop(); keep(typed, label, seconds)
    pane.end(); save(name, *size, shots)


def commands(name, width=118):
    """A terminal of our own drawing: the command is typed, then stands above what it really printed."""
    lines, shots, height = [], [], 0
    plain = lambda text, ink=INK: '<text x="0" y="13" xml:space="preserve" fill="%s">%s</text>' % (ink, html.escape(text)) if text.strip() else ""
    for label, command in COMMANDS:
        done = subprocess.run(command, shell=True, cwd=ROOT, capture_output=True, text=True, timeout=600)
        if done.returncode: sys.exit("%s\n%s%s" % (command, done.stdout, done.stderr))
        printed = [l.replace(str(ROOT), ".").expandtabs()[:width] for l in done.stdout.rstrip("\n").split("\n")]
        for upto in [*range(0, len(command), 6), len(command)]:
            shots.append(([*lines, plain("$ " + command[:upto], PINK)], "", label, 0.12))
        lines = [plain("$ " + command, PINK), *map(plain, printed)]; shots.append((lines, "", label, 3.5)); height = max(height, len(lines))
    save(name, width, height, [(rows + [""] * (height - len(rows)), *rest) for rows, *rest in shots])


if not PROGRAM.exists() or not (ROOT / "tmp/guide/home").exists(): sys.exit("first: make build try-demo")
shutil.rmtree(WORK, ignore_errors=True); os.makedirs(WORK / "home")
viewer("film.svg"); commands("film-commands.svg")
