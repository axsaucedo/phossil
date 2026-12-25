"""canvas.py DB [DAYS] : all sessions of the last days on one time line, a scene for engine-2d's `stage run`. A row for each project, a bar for each session: as long as it lasted, thicker with more calls.
Written and never run: the engine's program was not cleared to start here."""
import json, sys
import duckdb
db, days = sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 3
rows = duckdb.connect(db, read_only=True).execute("select key, agent, project, title, a, b, calls, failed from sessions where not helper and b > (select max(b) from sessions) - ? * 86400 order by a", [days]).fetchall()
last = max(r[5] for r in rows); first = last - days * 86400; W, picked = 1560, None; at = lambda t: 200 + max(0, (t - first) / (last - first)) * W; COLOR = {"claude": "pink", "codex": "blue", "copilot": "purple"}
names = sorted({r[2] for r in rows}, key=lambda p: -sum(r[6] for r in rows if r[2] == p))[:12]
def show():
    parts, y = [], 60
    for d in range(int(first // 86400) + 1, int(last // 86400) + 1):
        parts += [{"kind": "path", "d": "M0 0 L0 900", "box": 2, "w": 2, "h": 900, "line": "dim", "x": at(d * 86400), "y": 40, "quiet": True}, {"kind": "text", "text": __import__("datetime").datetime.fromtimestamp(d * 86400, __import__("datetime").timezone.utc).strftime("%a %d"), "size": 20, "color": "dim", "x": at(d * 86400) + 8, "y": 30}]
    for name in names:
        lanes = []   # sessions at the same time stand under each other
        for key, agent, project, title, a, b, calls, failed in (r for r in rows if r[2] == name):
            x, w, h = at(a), max(10, at(b) - at(a)), 8 + min(20, calls ** .5); lane = next((i for i, end in enumerate(lanes) if end < x), len(lanes)); lanes[lane:lane + 1] = [x + w + 6]
            parts.append({"id": key, "kind": "path", "d": f"M4 0 L{w - 4:.0f} 0 Q{w:.0f} 0 {w:.0f} 4 L{w:.0f} {h - 4:.0f} Q{w:.0f} {h:.0f} {w - 4:.0f} {h:.0f} L4 {h:.0f} Q0 {h:.0f} 0 {h - 4:.0f} L0 4 Q0 0 4 0 Z", "box": w, "w": w, "h": h, "fill": "red" if calls and failed / calls > .1 else COLOR[agent], "x": x, "y": y + lane * 32, "click": True})
        parts.append({"kind": "text", "text": name, "size": 22, "w": 180, "x": 0, "y": y}); y += 32 * max(1, len(lanes)) + 14
    about = next((r for r in rows if r[0] == picked), None)
    print(json.dumps({"gap": 10, "children": [{"kind": "text", "size": 30, "bold": True, "text": f"{about[3][:80]}" if about else f"{len(rows)} sessions in {days:g} days"}, {"kind": "text", "size": 22, "color": "dim", "text": f"{about[2]}, {about[6]} calls, {about[7]} failed" if about else "click a bar"}, {"flow": "free", "children": parts}]}), flush=True)
show()
for line in sys.stdin:
    e = json.loads(line); picked = e["id"] if e["event"] == "click" else picked; show()
