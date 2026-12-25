"""pane.py [PORT] : search all sessions from a terminal pane, tool output and helpers too. AgentsView does the finding.
Type to search. Up and down choose, Tab changes where it looks, Enter opens the session in the browser, Escape ends."""
import json, os, queue, re, select, shutil, subprocess, sys, termios, threading, time, tty, urllib.parse, urllib.request
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 18251
# Exactly this purple is what ph's shader lights in the pane in front.
NEON, PINK, BLUE, TEXT, DIM, AMBER = (184, 44, 255), (254, 94, 136), (0, 176, 255), (236, 228, 250), (138, 122, 168), (255, 180, 84)
WHERE = [("said", "messages"), ("all, with tool output", "messages,tool_input,tool_result")]
MARK = {"claude": ("◆", PINK), "codex": ("▣", BLUE), "copilot": ("»", (60, 230, 176))}
fg = lambda c, s: f"\x1b[38;2;{c[0]};{c[1]};{c[2]}m{s}\x1b[39m"
clean = lambda s: re.sub(r"[\x00-\x1f\x7f-\x9f]+", " ", s)
def ask(path, **q):
    with urllib.request.urlopen(f"http://127.0.0.1:{PORT}{path}?{urllib.parse.urlencode(q)}", timeout=10) as r: return json.load(r)
NAMES = {}
def find(words, where):
    if not NAMES: NAMES.update({s["id"]: s.get("first_message") or "" for s in ask("/api/v1/sessions", limit=500, include_one_shot="true")["sessions"]})
    if not words:
        return [{"id": s["id"], "agent": s["agent"], "project": s["project"], "name": s.get("first_message") or "", "when": s["ended_at"], "text": "", "at": 0} for s in ask("/api/v1/sessions", limit=60)["sessions"]]
    got = ask("/api/v1/search/content", pattern=words, limit=150, scope="all", include_one_shot="true", **{"in": WHERE[where][1]})["matches"]
    rows = {}
    for m in got:   # one row for each session, with its newest place
        r = rows.setdefault(m["session_id"], {"id": m["session_id"], "agent": m["agent"], "project": m["project"], "name": m.get("display_name") or NAMES.get(m["session_id"], ""), "when": m["timestamp"], "text": m["snippet"], "at": m["ordinal"], "helper": m.get("subordinate"), "place": m["location"], "times": 0}); r["times"] += 1
    return list(rows.values())
class State: words = ""; where = 1; rows = []; pick = 0; ms = 0; note = ""
def lines(s, w, h):
    """The whole pane as h strings, each at most w cells wide."""
    left = max(30, w * 5 // 9); out = [f" {fg(NEON, '❯')} {fg(TEXT, clean(s.words))}{fg(NEON, '▏')}", " " + fg(DIM, f"in {WHERE[s.where][0]}   {len(s.rows)} sessions found, {s.ms} ms   {s.note}"[: w - 2]), fg(NEON, "─" * w)]
    room = h - 4; top = max(0, min(s.pick - room // 2, len(s.rows) - room)); r = s.rows[s.pick] if s.rows else None; side = []
    if r:
        body = clean(r["text"]) or "Type to search in everything that was said and printed."
        for name, v in (("project", r["project"]), ("when", r["when"][:16].replace("T", " ")), ("where", (r.get("place") or "session").replace("_", " ") + (", in a helper" if r.get("helper") else "") + (f", {r['times']} times" if r.get("times", 1) > 1 else "")), ("id", r["id"])): side.append(fg(DIM, f"{name:8}") + fg(TEXT, v[: w - left - 12]))
        side.append(""); wide = w - left - 4
        for i in range(0, min(len(body), wide * (room - 6)), wide):
            piece = body[i:i + wide]; side.append(re.sub(re.escape(s.words), lambda m: fg(NEON, m[0]) if m[0] else "", piece, flags=re.I) if s.words else fg(DIM, piece))
    for y in range(room):
        i = top + y; cell = " " * left
        if i < len(s.rows):
            q = s.rows[i]; m, c = MARK.get(q["agent"], ("·", DIM)); tail = f"{q['project'][:12]:>12} {q['when'][5:10]}"; name = clean(q["name"])[: left - 25]
            cell = f" {fg(NEON, '▎') if i == s.pick else ' '}{fg(c, m)} {fg((255, 255, 255) if i == s.pick else TEXT, name)}{' ' * (left - 24 - len(name))}{fg(DIM, tail)} "
            if i == s.pick: cell = "\x1b[48;2;50;34;77m" + cell + "\x1b[49m"
        out.append(cell + fg((65, 32, 109), "│") + " " + (side[y] if y < len(side) else ""))
    return out + [" " + fg(DIM, "↑↓ choose   tab where   enter open in the browser   esc end")]
def main():
    s, jobs, done = State(), queue.Queue(), queue.Queue()
    def work():
        while True:
            job = jobs.get()
            while not jobs.empty(): job = jobs.get()   # only the newest words matter
            t = time.time()
            try: done.put((job, find(*job), round((time.time() - t) * 1000), ""))
            except Exception as e: done.put((job, [], 0, f"no answer: {type(e).__name__}"))
    threading.Thread(target=work, daemon=True).start(); jobs.put((s.words, s.where))
    fd = sys.stdin.fileno(); old = termios.tcgetattr(fd); tty.setcbreak(fd); sys.stdout.write("\x1b[?1049h\x1b[?25l"); size = None; dirty = True
    try:
        while True:
            while not done.empty():
                job, rows, ms, note = done.get()
                if job == (s.words, s.where): s.rows, s.ms, s.note, s.pick, dirty = rows, ms, note, 0, True
            now = shutil.get_terminal_size()
            if dirty or now != size:
                size, dirty = now, False
                sys.stdout.write("\x1b[?2026h\x1b[H" + "\r\n".join(l + "\x1b[0m\x1b[K" for l in lines(s, *size)) + "\x1b[?2026l"); sys.stdout.flush()
            if not select.select([fd], [], [], 0.03)[0]: continue
            key = os.read(fd, 64).decode(errors="ignore"); dirty = True; before = (s.words, s.where)
            if key == "\x1b": return
            if key in ("\x1b[A", "\x1bOA"): s.pick = max(0, s.pick - 1)
            elif key in ("\x1b[B", "\x1bOB"): s.pick = min(max(0, len(s.rows) - 1), s.pick + 1)
            elif key == "\t": s.where = 1 - s.where
            elif key in ("\x7f", "\b"): s.words = s.words[:-1]
            elif key in ("\r", "\n") and s.rows:
                r = s.rows[s.pick]; subprocess.run(["/usr/bin/open", f"http://127.0.0.1:{PORT}/sessions/{r['id'].replace(':', '/')}?msg={r['at']}"])
            elif not key.startswith("\x1b"): s.words += "".join(c for c in key if c.isprintable())
            # Its index knows pieces of three letters. Fewer make it read every output, which took 12 s.
            if (s.words, s.where) != before and len(s.words) not in (1, 2): jobs.put((s.words, s.where))
    finally: sys.stdout.write("\x1b[?25h\x1b[?1049l"); sys.stdout.flush(); termios.tcsetattr(fd, termios.TCSADRAIN, old)
if __name__ == "__main__": main()
