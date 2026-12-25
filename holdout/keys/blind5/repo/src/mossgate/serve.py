"""The page on the tablet."""
import datetime
import html
import http.server
import urllib.parse

from mossgate import report, settings, store

TOOLS = """SELECT name, shelf, EXISTS (SELECT 1 FROM loans WHERE tool_id = tools.id AND back_on IS NULL) AS gone
           FROM tools ORDER BY name"""


def listing(title, lines):
    return f"<h1>{title}</h1>\n<ul>\n" + "".join(f"<li>{html.escape(line)}</li>\n" for line in lines) + "</ul>\n"


def last_copy():
    names = sorted(path.stem for path in settings.db_path().parent.glob("backup-*.db"))
    return f"<p>Last copy: {names[-1][7:]}</p>\n" if names else "<p>No copy of this list yet.</p>\n"


def tools(con, part=""):
    rows = [row for row in con.execute(TOOLS) if part.lower() in row["name"].lower()]
    return [f"{row['name']}, shelf {row['shelf']}{', out' * row['gone']}" for row in rows]


def page(con, path, today):
    path, _, rest = path.partition("?")
    if path == "/":
        return 200, '<p><a href="/late">Late</a></p>\n' + listing("Tools", tools(con)) + last_copy()
    if path == "/find":
        part = urllib.parse.parse_qs(rest).get("q", [""])[0]
        found = tools(con, part)
        nothing = html.escape(settings.text("not_found").format(query=part).strip(), quote=False)
        return 200, listing("Tools", found) if found else f"<p>{nothing}</p>\n"
    if path == "/late":
        rows = report.late(con, today)
        return 200, listing("Late", [f"{r['tool']}, {r['member']}, {r['days']} days" for r in rows])
    return 404, "<h1>404</h1>\n"


def run():
    con = store.connect(alone=True)

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            status, body = page(con, self.path, datetime.date.today())
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body.encode())

    port = settings.load()["port"]
    print(f"the shed is open on port {port}", flush=True)
    http.server.HTTPServer(("127.0.0.1", port), Handler).serve_forever()
