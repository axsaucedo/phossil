"""view.py HOME FOLDER,FOLDER... [--db FILE] [--ext FILE] [--ph PH] : sessions of Claude Code, Codex and Copilot in a terminal pane.
Type to search. HOME is never guessed, and only sessions in the folders are read."""
import argparse, json, os, queue, re, select, shutil, signal, subprocess, sys, termios, threading, time, tty, unicodedata
from datetime import datetime, timezone
sys.dont_write_bytecode = True
from store import Store
# ph lights exactly NEON and DEEP in the pane in front. The rest are its stops, states and selection.
NEON, DEEP, BLUE, PINK, PURPLE = (184, 44, 255), (55, 13, 77), (0, 176, 255), (254, 94, 136), (176, 135, 255)
TEXT, SOFT, DIM, FAINT, PICK = (236, 230, 250), (190, 178, 215), (132, 118, 162), (62, 44, 92), (50, 34, 77)
AMBER, GREEN, RED, WHITE = (255, 180, 84), (60, 230, 176), (255, 85, 120), (255, 255, 255)
MARK = {"claude": ("◆", PINK), "codex": ("▣", BLUE), "copilot": ("»", PURPLE)}
STATE = {"blocked": ("●", AMBER, "waits for you"), "working": ("◐", BLUE, "works"), "done": ("✓", GREEN, "done, not seen"), "error": ("✕", RED, "ended with an error"), "idle": ("○", DIM, "idle"), "unknown": ("·", DIM, "")}
CTRL = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|[\x00-\x08\x0b-\x1f\x7f-\x9f]")

def wide(s): return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)
def clean(s): return CTRL.sub("", s.expandtabs(4)).replace("\n", " ")
def fit(s, n):
    """Exactly n cells: cut or filled."""
    if s.isascii(): return s[:n].ljust(n) if len(s) <= n else s[: max(0, n - 1)] + "…" if n > 0 else ""
    out, w = "", 0
    for c in s:
        k = wide(c)
        if w + k > n - 1 and wide(s) > n: return out + "…" + " " * (n - 1 - w)
        out, w = out + c, w + k
    return out + " " * (n - w)
def wrap(s, n):
    out = []
    for line in s.split("\n"):
        line = CTRL.sub("", line.expandtabs(4)); 
        while wide(line) > n:
            at, w = 0, 0
            while at < len(line) and w + wide(line[at]) <= n: w += wide(line[at]); at += 1
            space = line.rfind(" ", 0, at); at = space + 1 if space > n // 2 else max(1, at); out.append(line[:at].rstrip()); line = line[at:]
        out.append(line)
    return out
def span(secs): return f"{secs:.0f}s" if secs < 60 else f"{secs / 60:.0f}m" if secs < 5400 else f"{secs / 3600:.1f}h"
def many(n): return f"{n:,}" if n < 10000 else f"{n / 1000:.0f}k" if n < 1e6 else f"{n / 1e6:.1f}M"
def ago(ts, now): d = now - ts; return "now" if d < 60 else f"{d / 60:.0f}m" if d < 3600 else f"{d / 3600:.0f}h" if d < 86400 else f"{d / 86400:.0f}d"
def clock(ts, form="%d %b %H:%M"): return datetime.fromtimestamp(ts, timezone.utc).strftime(form)   # the store has local time
def mix(a, b, t): return tuple(round(x + (y - x) * t) for x, y in zip(a, b))

class Row:
    """One line of the screen, made of coloured pieces."""
    def __init__(self, ground=None): self.parts, self.w, self.ground = [], 0, ground
    def add(self, s, fg=TEXT, n=None, bg=None, bold=False):
        s = fit(s, n) if n is not None else s; self.w += wide(s); self.parts.append((s, fg, bg or self.ground, bold)); return self
    def to(self, n): return self.add(" " * max(0, n - self.w))
    def marked(self, s, words, fg, n):
        """Text with what was searched lit up."""
        s = fit(s, n); at = 0; low = s.lower(); words = words.lower()
        while words and (i := low.find(words, at)) >= 0: self.add(s[at:i], fg); self.add(s[i:i + len(words)], NEON, bold=True); at = i + len(words)
        return self.add(s[at:], fg)
    def ansi(self, width):
        out, w = "", 0
        for s, fg, bg, bold in self.parts:
            if w >= width: break
            if w + wide(s) > width: s = fit(s, width - w)
            w += wide(s); out += f"\x1b[{1 if bold else 22};38;2;{fg[0]};{fg[1]};{fg[2]};" + (f"48;2;{bg[0]};{bg[1]};{bg[2]}m" if bg else "49m") + s
        return out + "\x1b[0m\x1b[K"

class View:
    def __init__(self, store, ph):
        self.store, self.ph = store, ph; self.words, self.pick, self.screen, self.helpers = "", 0, "list", False
        self.rows, self.hits, self.live, self.note, self.dirty, self.took = [], {}, {}, "", True, 0
        self.jobs, self.done = queue.Queue(), queue.Queue(); self.open = None; self.facts = None; self.size = (0, 0); self.spots = []; self.reading = True
        for work in (self.search, self.watch): threading.Thread(target=work, daemon=True).start()

    # What happens beside the drawing
    def search(self):
        while True:
            words = self.jobs.get()
            while not self.jobs.empty(): words = self.jobs.get()
            began, hits = time.time(), {}
            def hit(key, at, ts, where, text): h = hits.setdefault(key, [0, at, ts, where, text]); h[0] += 1
            for key, line, ts, who, text in self.store.find_said(words): hit(key, line, ts, {"person": "you", "agent": "the agent", "program": "a program"}[who], text)
            self.done.put(("hits", words, dict(hits), False, time.time() - began))
            if len(words) < 2: continue
            edges, count = [1e12, *self.store.edges(), 0], 0
            for newest, oldest in zip(edges, edges[1:]):
                if not self.jobs.empty(): break   # he typed on
                for key, line, ts, tool, what, printed, named in self.store.find_calls(words, newest, oldest): hit(key, line, ts, f"{tool}" + ("" if named else " printed"), what if named else printed); count += 1
                self.done.put(("hits", words, dict(hits), count >= 400 or oldest == 0, time.time() - began))
                if count >= 400: break

    def watch(self):
        """Reads new sessions, and asks ph who is live."""
        while True:
            try:
                read = self.store.refresh(); self.done.put(("read", read)) if read or self.reading else None
                if self.ph:
                    panes = json.loads(subprocess.run([*self.ph, "ls", "--json"], capture_output=True, text=True, timeout=5).stdout or "[]")
                    self.done.put(("live", {p["session"]: p for p in panes if p.get("session")}))
            except Exception as error: self.done.put(("note", f"{type(error).__name__}: {str(error)[:80]}"))
            time.sleep(2)

    def take(self):
        while not self.done.empty():
            kind, *got = self.done.get(); self.dirty = True
            if kind == "read": self.reading = False; self.all = self.store.sessions(True); self.facts = None; self.choose()
            elif kind == "hits" and got[0] == self.words: self.hits, self.whole, self.took = got[1], got[2], got[3]; self.choose()
            elif kind == "live" and got[0] != self.live: self.live = got[0]; self.choose()
            elif kind == "note": self.note = got[0]

    def choose(self):
        """The sessions that the list shows."""
        keep = self.rows[self.pick][0] if self.rows and self.pick else None; rows = getattr(self, "all", [])
        if self.words: rows = sorted((r for r in rows if r[0] in self.hits or self.words.lower() in f"{r[3]} {r[2]} {r[4]}".lower()), key=lambda r: -(self.hits[r[0]][2] if r[0] in self.hits else r[6]))
        elif not self.helpers: rows = [r for r in rows if not r[13]]
        if not self.words: rows = sorted(rows, key=lambda r: (0 if self.state(r) == "blocked" else 1, -r[6]))
        self.rows = rows; self.pick = next((i for i, r in enumerate(rows) if r[0] == keep), 0) if keep else min(self.pick, max(0, len(rows) - 1))

    def state(self, r): return None if r[13] else (self.live.get(r[1]) or {}).get("state")

    # Drawing
    def draw(self):
        w, h = self.size = tuple(shutil.get_terminal_size()); self.spots = []
        body = {"list": self.list, "read": self.read, "facts": self.insights}[self.screen](w, h - 3)
        keys = {"list": "type to search   ↑↓ choose   ⏎ read   ⇥ insights   ^H helpers   ^O go to its pane or resume   esc clear, then end", "read": "↑↓ move   ⏎ open and close   n p your messages   f failures   / search in it   ^O pane   esc back", "facts": "↑↓ move   ⇥ sessions   esc back"}[self.screen]
        head = Row().add(" φ ", NEON, bold=True); 
        for name, at in (("sessions", ("list", "read")), ("insights", ("facts",))): 
            on = self.screen in at; self.spots.append((0, head.w, head.w + len(name) + 2, "list" if name == "sessions" else "facts")); head.add(f" {name} ", WHITE if on else DIM, bg=PICK if on else None, bold=on)
        head.add("  "); box = self.open["find"] if self.screen == "read" and self.open["find"] is not None else self.words
        head.add("❯ ", NEON).add(box, WHITE).add("▏", NEON)
        if not box: head.add("search what was said, run and printed", FAINT)
        right = self.note or ("reading the sessions ..." if self.reading else f"{len(self.hits)} sessions in {self.took * 1000:.0f} ms" + ("" if self.whole else " ...") if self.words else f"{len(self.rows)} sessions"); head.to(w - len(right) - 1).add(right, DIM)
        lines = [head, Row().add("━" * w, NEON), *body[: h - 3]]; lines += [Row()] * (h - 1 - len(lines)); lines.append(Row().add(" " + keys, DIM))
        return [l.ansi(w) for l in lines]

    def list(self, w, h):
        now = time.time() + time.localtime().tm_gmtoff; left = max(40, w * 3 // 5) if w > 90 else w; side = self.beside(w - left - 3, h) if w > 90 else []; out = []
        top = max(0, min(self.pick - h // 2, len(self.rows) - h)); self.top = top
        for y in range(h):
            i = top + y; row = Row(PICK if i == self.pick and self.rows else None)
            if i < len(self.rows):
                r = self.rows[i]; mark, colour = MARK[r[2]]; live = STATE.get(self.state(r)); on = i == self.pick; self.spots.append((y + 2, 0, left, ("pick", i)))
                row.add("▎" if on else " ", NEON).add(live[0] if live else " ", live[1] if live else DIM).add(" ").add(mark, colour).add("  ↳ " if r[13] else " ", DIM)
                title = clean(r[4]) or "(nothing said)"; tail = 31; row.marked(title, self.words, WHITE if on else TEXT, left - row.w - tail)
                row.add(" ").add(r[3], SOFT, 11).add(f"{r[7]:>6,}", DIM).add(f"{r[8]:>5}" if r[8] else "     ", RED if r[8] > 9 else mix(DIM, RED, .5)).add(f"{ago(r[6], now):>5}", DIM)
            row.to(left); row.ground = None; row.add(" ")
            if w > 90:
                row.add("│", FAINT).add(" ")
                if y < len(side): row.parts += side[y].parts; row.w += side[y].w
            out.append(row)
        if not self.rows and not self.reading: out[1] = Row().add("   nothing found", DIM)
        return out

    def beside(self, w, h):
        if not self.rows: return []
        r = self.rows[self.pick]; out = []; hit = self.hits.get(r[0]) if self.words else None; pane = self.live.get(r[1]) if not r[13] else None
        for line in wrap(clean(r[4])[:240], w)[:3]: out.append(Row().add(line, WHITE, bold=True))
        out.append(Row())
        if pane:
            m = STATE.get(pane["state"], STATE["unknown"]); out.append(Row().add(f"{m[0]} {m[2]}", m[1], bold=True).add(f"  in pane {pane['pane']}", DIM)); 
            if pane.get("message"): out += [Row().add(l, AMBER if pane["state"] == "blocked" else SOFT) for l in wrap(clean(pane["message"]), w)[:3]]
            out.append(Row())
        def fact(name, value, colour=TEXT): out.append(Row().add(name, DIM, 11).add(value, colour))
        fact("project", r[3]); fact("agent", r[2] + (", a helper" if r[13] else ""), MARK[r[2]][1]); fact("when", f"{clock(r[5])} to {clock(r[6], '%H:%M' if r[6] - r[5] < 72000 else '%d %b %H:%M')}"); fact("you wrote", f"{r[11]} messages")
        fact("calls", f"{r[7]:,}"); fact("failed", f"{r[8]:,}" + (f"  {100 * r[8] / r[7]:.0f}%" if r[7] else ""), RED if r[8] else TEXT)
        if r[9]: fact("refused", str(r[9]), AMBER)
        if r[10]: fact("waited", span(r[10]), AMBER)
        fact("tokens out", many(r[12]))
        if not r[13] and (n := sum(1 for x in self.all if x[13] and x[1] == r[1])): fact("helpers", str(n))
        out.append(Row())
        if hit:
            out.append(Row().add(f"{hit[0]} times, last: ", DIM).add(hit[3], PINK).add(f"  {clock(hit[2])}", DIM)); text = hit[4]; at = max(0, text.lower().find(self.words.lower()) - 160)
            for line in wrap(text[at:at + 1400], w)[: h - len(out)]: out.append(Row().marked(line, self.words, SOFT, w))
        else:
            for who, text in self.last(r[0]): 
                out.append(Row().add(who, PINK if who == "you" else BLUE)); out += [Row().add(l, SOFT) for l in wrap(text.strip()[:600], w)[:5]]; out.append(Row())
        return out[:h]

    def last(self, key):
        if getattr(self, "lastkey", None) != key: self.lastkey = key; self.lasts = [("you" if who == "person" else "the agent", words) for who, words in reversed(self.store.ask("select who, words from said where key=? and who<>'program' order by line desc limit 4", key))]
        return self.lasts

    # Reading one session
    def enter(self, key=None, line=None):
        r = next((r for r in self.all if r[0] == key), None) if key else self.rows[self.pick] if self.rows else None
        if not r: return
        items = []
        for one in self.store.read(r[0]):
            if one[1] == 0: items.append({"kind": one[2], "line": one[0], "ts": one[3], "text": one[4], "open": one[2] == "person" or len(one[4]) < 900})
            else:
                if not items or items[-1]["kind"] != "calls": items.append({"kind": "calls", "line": one[0], "ts": one[5], "calls": [], "open": False})
                items[-1]["calls"].append({"line": one[0], "tool": one[2], "one": clean(one[3]), "what": one[3], "ts": one[4 + 0], "secs": one[5 + 0], "outcome": one[6], "by": one[7], "wait": one[8], "size": one[9], "at": one[10], "file": one[11], "open": False, "out": None})
        for item in items:
            if item["kind"] == "calls": item["ts"] = item["calls"][0]["ts"]; item["open"] = len(item["calls"]) <= 3
        self.open = {"r": r, "items": items, "top": 0, "pick": 0, "find": None, "lines": None, "w": 0}; self.screen = "read"
        if line is None and self.words and r[0] in self.hits: line = self.hits[r[0]][1]
        if line is not None: self.jump(lambda i, c: (c or i)["line"] >= line, show=True)

    def lay(self, w):
        """All lines of the open session. Each knows its item and its call."""
        o = self.open
        if o["lines"] is not None and o["w"] == w: return o["lines"]
        lines, inner, find = [], min(w - 6, 140), o["find"] if o["find"] else self.words if self.words else ""
        for i, item in enumerate(o["items"]):
            if item["kind"] == "calls":
                calls = item["calls"]; bad = sum(c["outcome"] == "failed" for c in calls); no = sum(c["outcome"] == "refused" for c in calls); took = sum(c["secs"] or 0 for c in calls); tools = {}
                for c in calls: tools[c["tool"]] = tools.get(c["tool"], 0) + 1
                row = Row().add("▾ " if item["open"] else "▸ ", NEON).add(f"{len(calls)} call{'s' * (len(calls) > 1)}", SOFT, bold=True).add("  " + ", ".join(f"{t} {n}" for t, n in sorted(tools.items(), key=lambda t: -t[1])[:4]), DIM)
                if bad: row.add(f"  {bad} failed", RED)
                if no: row.add(f"  {no} refused", AMBER)
                lines.append((row.add(f"  {span(took)}", DIM), i, None))
                if item["open"]:
                    for c in calls:
                        sign, colour = {"ok": ("·", DIM), "failed": ("✕", RED), "refused": ("⊘", AMBER), "stopped": ("■", AMBER)}.get(c["outcome"], ("?", DIM)); row = Row().add("  ").add(sign + " ", colour).add(c["tool"], PURPLE, 8).add(" ").marked(c["one"], find, TEXT if c["outcome"] == "ok" else colour, max(10, inner - 24))
                        lines.append((row.add(f" {span(c['secs']):>5}" if c["secs"] is not None else "      ", AMBER if c["wait"] else DIM), i, c))
                        if c["open"]:
                            text = c["out"] if c["out"] is not None else self.output(c); shown = wrap((c["what"] + "\n" if len(c["what"]) > inner - 24 else "") + text, inner - 6)
                            lines += [(Row().add("    ┆ ", FAINT).marked(l, find, SOFT, inner - 6), i, c) for l in shown[:400]]
                            if len(shown) > 400: lines.append((Row().add(f"    ┆ {len(shown) - 400} more lines", DIM), i, c))
                lines.append((Row(), i, None)); continue
            name, colour, ground = {"person": ("you", PINK, (30, 16, 46)), "agent": ("the agent", BLUE, None), "program": ("a program", DIM, None)}[item["kind"]]; text = wrap(item["text"].strip(), inner - 2)
            lines.append((Row(ground).add("▌" if ground else " ", colour).add(name, colour, bold=True).add(f"  {clock(item['ts'], '%a %H:%M')}", DIM).to(inner), i, None))
            for l in text if item["open"] else text[:6]: lines.append((Row(ground).add("▌" if ground else " ", colour).marked(l, find, WHITE if ground else SOFT, inner - 1), i, None))
            if not item["open"] and len(text) > 6: lines.append((Row().add(f" ▸ {len(text) - 6} more lines", DIM), i, None))
            lines.append((Row(), i, None))
        o["lines"], o["w"] = lines, w; return lines

    def output(self, c):
        """What a call printed, whole, from the session's own file."""
        c["out"] = "(no result)"
        if c["at"]:
            with open(c["file"], "rb") as f:
                for n, raw in enumerate(f, 1):
                    if n == c["at"]: record = json.loads(raw); break
            seek = [record]; best = ""
            while seek:
                one = seek.pop()
                if isinstance(one, dict):
                    for k, v in one.items():
                        if k in ("content", "aggregated_output", "output", "text", "stdout") and isinstance(v, str) and len(v) > len(best): best = v
                        elif isinstance(v, (dict, list)): seek.append(v)
                elif isinstance(one, list): seek += one
            c["out"] = best or "(printed nothing)"
        return c["out"]

    def read(self, w, h):
        o = self.open; lines = self.lay(w); r = o["r"]; o["pick"] = max(0, min(o["pick"], len(lines) - 1)); room = h - 2
        if o["pick"] < o["top"]: o["top"] = o["pick"]
        if o["pick"] >= o["top"] + room: o["top"] = o["pick"] - room + 1
        o["top"] = max(0, min(o["top"], max(0, len(lines) - room))); mark, colour = MARK[r[2]]; pane = self.live.get(r[1]) if not r[13] else None
        head = Row().add(f" {mark} ", colour).add(clean(r[4]), WHITE, max(10, w - 62), bold=True).add(f"  {r[3]}  {clock(r[5])}  {r[7]:,} calls ", DIM).add(f" {r[8]} failed" if r[8] else "", RED); 
        if pane: m = STATE.get(pane["state"], STATE["unknown"]); head.add(f"  {m[0]} {m[2]}", m[1])
        out = [head, Row()]; part = min(room, max(1, room * room // max(1, len(lines)))); at = (room - part) * o["top"] // max(1, len(lines) - room) if len(lines) > room else -1
        for y in range(room):
            row = Row()
            if o["top"] + y < len(lines):
                line, i, c = lines[o["top"] + y]; on = o["top"] + y == o["pick"]; self.spots.append((y + 4, 0, w - 2, ("line", o["top"] + y))); row.add("▎" if on else " ", NEON).add("  ")
                row.parts += [(s, f, PICK if on else b, bold) for s, f, b, bold in line.parts]; row.w += line.w
            row.to(w - 1).add("┃" if at <= y < at + part and at >= 0 else " ", PURPLE); out.append(row)
        return out

    def jump(self, wanted, step=1, show=False):
        """To the next item or call that is wanted. Opens what hides it."""
        o = self.open; lines = self.lay(o["w"] or self.size[0] or 120); here = lines[o["pick"]][1] if lines else 0; inside = lines[o["pick"]][2] if lines else None; order = [(i, c) for i, item in enumerate(o["items"]) for c in [None, *item.get("calls", [])]]
        now = next((n for n, (i, c) in enumerate(order) if i == here and c is inside), 0); span_ = range(0 if show else now + step, len(order)) if step > 0 else range(now - 1, -1, -1)
        for n in span_:
            i, c = order[n]
            if wanted(o["items"][i], c):
                if c: o["items"][i]["open"] = True; c["open"] = c["open"] or show or c["outcome"] == "failed"; 
                elif show: o["items"][i]["open"] = True
                o["lines"] = None; lines = self.lay(o["w"] or self.size[0]); o["pick"] = next(k for k, l in enumerate(lines) if l[1] == i and l[2] is c); o["top"] = max(0, o["pick"] - 5); return

    # The first look at everything
    def insights(self, w, h):
        if self.facts is None: self.facts = self.gather()
        f = self.facts; out = [Row()]; now = f["days"][-1] if f["days"] else 0
        row = Row().add(" ")
        for name, value, colour in f["big"]: row.add(f" {value}", colour, bold=True).add(f" {name}   ", DIM)
        out += [row, Row()]; days = f["days"][-min(len(f["days"]), (w - 12) // 3):]; top = max((sum(f["day"].get((d, a), 0) for a in MARK) for d in days), default=1) or 1; tall = 7; each = max(3, min(8, (w - 12) // max(1, len(days))))
        out.append(Row().add("  calls a day   ", SOFT, bold=True).add("◆ claude  ", PINK).add("▣ codex  ", BLUE).add("» copilot", PURPLE).add("   ✕ failed", RED))
        for y in range(tall, 0, -1):
            row = Row().add(f"{many(round(top * y / tall)):>6} " if y in (tall, 4) else "       ", FAINT if y not in (tall, 4) else DIM)
            for d in days:
                low = (y - 1) / tall * top; high = y / tall * top; at = 0; cell = None; total = sum(f["day"].get((d, a), 0) for a in MARK)
                for a in MARK:
                    n = f["day"].get((d, a), 0)
                    if at <= low < at + n: cell = MARK[a][1]
                    at += n
                part = min(1, (total - low) / (high - low)) if total > low else 0; row.add(" ▁▂▃▄▅▆▇█"[round(part * 8)] * (each - 1), cell or DIM).add(" ")
            out.append(row)
        row, bad = Row().add("       "), Row().add("     ✕ ", RED)
        for d in days: row.add(clock(d * 86400, "%d"), DIM, each); n = f["bad"].get(d, 0); bad.add(many(n) if n else "·", RED if n else FAINT, each)
        out += [row, bad, Row()]
        one = w < 112; half = w - 4 if one else (w - 4) // 2; left, right = [], []   # a narrow pane has everything in one column
        left.append(Row().add("  when you work", SOFT, bold=True)); most = max(f["hour"].values(), default=1)
        left.append(Row().add("       " + "".join(f"{x:<6}" for x in range(0, 24, 3)), DIM))
        for d, name in enumerate(("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")):
            row = Row().add(f"  {name}  ", DIM)
            for x in range(24): n = f["hour"].get((d, x), 0); row.add("██" if n else "··", mix((44, 18, 70), NEON, (n / most) ** .5) if n else FAINT)
            left.append(row)
        def bars(name, rows, room, colour):
            side = [Row().add(name, SOFT, bold=True)]; peak = max((r[1] for r in rows), default=1) or 1; wide_ = max(6, room - 34)
            for label, n, say, c in rows: k = n / peak * wide_; side.append(Row().add(label, TEXT, 15).add("█" * int(k) + (" ▏▎▍▌▋▊▉"[int(k % 1 * 8)] if k % 1 > .1 else ""), c or colour, wide_ + 1).add(f" {say}", DIM))
            return side + [Row()]
        right += bars("projects, by calls", f["projects"], half, PURPLE); right += bars("waiting", f["waits"], half, AMBER); left.append(Row()); left += [Row_shift(r) for r in bars("what fails most", f["fails"], half - 2, RED)]; right += bars("tokens written, by model", f["models"], half, BLUE)
        if one: left += [Row_shift(r) for r in right]; right = []
        for y in range(max(len(left), len(right))):
            row = left[y] if y < len(left) else Row(); row.to(half + 2)
            if y < len(right): row.parts += right[y].parts; row.w += right[y].w
            out.append(row)
        self.deep = len(out); self.down = max(0, min(getattr(self, "down", 0), len(out) - h)); return out[self.down:]

    def gather(self):
        ask = self.store.ask; day = {(int(d), a): n for d, a, n in ask("select floor(ts/86400), agent, count(*) from calls where ts > (select max(ts) from calls) - 30*86400 group by all")}; days = sorted({d for d, _ in day}); days = list(range(days[0], days[-1] + 1)) if days else []
        total, failed, refused, waited = ask("select count(*), count(*) filter (outcome='failed'), count(*) filter (outcome='refused'), coalesce(sum(secs) filter (wait is not null),0) from calls")[0]; n, helpers, out = ask("select count(*) filter (not helper), count(*) filter (helper), coalesce(sum(output),0) from sessions")[0]
        return {"day": day, "days": days, "bad": {int(d): n for d, n in ask("select floor(ts/86400), count(*) from calls where outcome='failed' group by 1")}, "hour": {(int(d), int(h)): n for d, h, n in ask("select (floor(ts/86400)::bigint+3)%7, floor(ts/3600)::bigint%24, count(*) from said where who='person' group by all")},
            "big": [("sessions", f"{n:,}", WHITE), ("helpers", f"{helpers:,}", WHITE), ("calls", many(total), WHITE), ("failed", f"{100 * failed / max(1, total):.1f}%", RED), ("refused", str(refused), AMBER), ("waited", span(waited), AMBER), ("tokens written", many(out), BLUE)],
            "projects": [(p or "?", n, f"{many(n)}  {100 * b / n:.0f}% failed", None) for p, n, b in ask("select project, count(*), count(*) filter (outcome='failed') from calls group by 1 order by 2 desc limit 7")],
            "waits": [(k, s, f"{span(s)}  {n} times", None) for k, n, s in ask("select wait, count(*), sum(secs) from calls where wait is not null and secs is not null group by 1 order by 3 desc")] or [("none", 0, "", None)],
            "fails": [(w, n, f"{n:,}  {a}", MARK[a][1]) for w, a, n in ask("select case when tool in ('Bash','bash','exec_command','command','shell') then regexp_extract(what, '^(\\S+( -m)?( [a-z][\\w-]*)?)', 1) else tool end k, agent, count(*) n from calls where outcome='failed' group by all order by n desc limit 7")],
            "models": [((m or "?").replace("claude-", ""), o, many(o), None) for m, o in ask("select model, sum(output) from used group by 1 order by 2 desc limit 5")]}

    # Keys and mouse
    def key(self, k):
        self.dirty, self.note = True, ""; o = self.open if self.screen == "read" else None
        if k.startswith("\x1b[<"):
            what, x, y = (int(n) for n in k[3:-1].split(";"))
            if what in (64, 65): self.move(-3 if what == 64 else 3)
            elif what == 0 and k.endswith("M"):
                for row, a, b, does in self.spots:
                    if row == y - 1 and a <= x - 1 < b:
                        if does == "list" or does == "facts": self.screen = does
                        elif does[0] == "pick": again = self.pick == does[1]; self.pick = does[1]; self.enter() if again else None
                        else: self.open["pick"] = does[1]; self.toggle()
                        break
            return True
        moves = {"\x1b[A": -1, "\x1bOA": -1, "\x1b[B": 1, "\x1bOB": 1, "\x1b[5~": -self.size[1] + 6, "\x1b[6~": self.size[1] - 6, "\x1b[H": -10**9, "\x1b[F": 10**9}
        if k in moves: self.move(moves[k])
        elif k == "\t": self.screen = "facts" if self.screen != "facts" else "list"
        elif k == "\x0f": self.go()
        elif o and o["find"] is not None and k in ("\r", "\x1b"):
            if k == "\x1b" or not o["find"]: o["find"] = None; o["lines"] = None
            else: self.seek(o["find"])
        elif o and o["find"] is not None and (k in ("\x7f", "\b") or k.isprintable()): o["find"] = o["find"][:-1] if k in ("\x7f", "\b") else o["find"] + k; o["lines"] = None
        elif k == "\x1b":
            if self.screen != "list": self.screen = "list"
            elif self.words: self.words, self.hits = "", {}; self.pick = 0; self.choose()
            else: return False
        elif o:
            if k in ("\r", " "): self.toggle()
            elif k in "jk": self.move(1 if k == "j" else -1)
            elif k in "np": self.jump(lambda i, c: not c and i["kind"] == "person", 1 if k == "n" else -1)
            elif k in "fF": self.jump(lambda i, c: c and c["outcome"] == "failed", 1 if k == "f" else -1)
            elif k == "/": o["find"] = ""
            elif k == "q": self.screen = "list"
        elif self.screen == "list":
            if k == "\r": self.enter()
            elif k == "\x08": self.helpers = not self.helpers; self.choose()
            elif k == "\x7f": self.typed(self.words[:-1])
            elif k == "\x15": self.typed("")
            elif k.isprintable(): self.typed(self.words + k)
        return True

    def typed(self, words):
        self.words, self.pick, self.whole = words, 0, False
        if words: self.jobs.put(words)
        else: self.hits = {}
        self.choose()

    def seek(self, words):
        o = self.open; low = words.lower(); self.jump(lambda i, c: low in ((c["what"] + (c["out"] or "")) if c else i.get("text", "")).lower(), show=False)

    def move(self, by):
        if self.screen == "list": self.pick = max(0, min(len(self.rows) - 1, self.pick + by))
        elif self.screen == "read": self.open["pick"] = max(0, min(len(self.lay(self.size[0])) - 1, self.open["pick"] + by))
        else: self.down = max(0, getattr(self, "down", 0) + by)

    def toggle(self):
        o = self.open; lines = self.lay(self.size[0]); _, i, c = lines[o["pick"]]; one = c or o["items"][i]; one["open"] = not one["open"]; o["lines"] = None; o["pick"] = next(n for n, l in enumerate(self.lay(self.size[0])) if l[1] == i and l[2] is c)

    def go(self):
        """To the pane where this session lives, or a new one that goes on with it."""
        r = self.open["r"] if self.screen == "read" else self.rows[self.pick] if self.rows else None
        if not self.ph: self.note = "no ph here: start it with --ph"; return
        if r: pane = self.live.get(r[1]); done = subprocess.run([*self.ph, "focus", pane["pane"]] if pane else [*self.ph, "open", r[1], "--tab"], capture_output=True, text=True); self.note = (done.stderr.strip() or f"went to {pane['pane'] if pane else done.stdout.strip()}")[:80]

def Row_shift(r): s = Row().add("  "); s.parts += r.parts; s.w += r.w; return s

def main():
    a = argparse.ArgumentParser(description=__doc__); a.add_argument("home"); a.add_argument("folders"); a.add_argument("--db"); a.add_argument("--ext", required=True); a.add_argument("--ph"); a = a.parse_args()
    view = View(Store(a.db or ":memory:", a.home, a.folders.split(","), a.ext), a.ph.split() if a.ph else None)
    fd = sys.stdin.fileno(); old = termios.tcgetattr(fd); tty.setraw(fd); shown = []; put = lambda s: (sys.stdout.write(s), sys.stdout.flush()); put("\x1b[?1049h\x1b[?25l\x1b[?1000h\x1b[?1006h"); signal.signal(signal.SIGWINCH, lambda *_: setattr(view, "dirty", True)); alive = True
    try:
        while alive:
            view.take()
            if view.dirty:
                view.dirty = False; lines = view.draw(); fresh = "".join(f"\x1b[{y + 1}H{l}" for y, l in enumerate(lines) if y >= len(shown) or shown[y] != l)
                if len(lines) != len(shown): fresh = "\x1b[2J" + "".join(f"\x1b[{y + 1}H{l}" for y, l in enumerate(lines))
                shown = lines; put("\x1b[?2026h" + fresh + "\x1b[?2026l")
            try: ready = select.select([fd], [], [], 0.03)[0]
            except InterruptedError: continue
            if ready:
                for k in re.findall(r"\x1b\[<[\d;]+[mM]|\x1b\[[\d;]*[A-Za-z~]|\x1bO.|\x1b|.", os.read(fd, 4096).decode(errors="ignore"), re.S):
                    if k == "\x03" or not view.key(k): alive = False; break
    finally: put("\x1b[?1006l\x1b[?1000l\x1b[?25h\x1b[?1049l"); termios.tcsetattr(fd, termios.TCSADRAIN, old)

if __name__ == "__main__": main()
