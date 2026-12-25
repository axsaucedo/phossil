"""The page on the tablet."""
import datetime
import html
import http.server

from mossgate import settings, store

TOOLS = """SELECT name, shelf, EXISTS (SELECT 1 FROM loans WHERE tool_id = tools.id AND back_on IS NULL) AS gone
           FROM tools ORDER BY name"""


def listing(title, lines):
    return f"<h1>{title}</h1>\n<ul>\n" + "".join(f"<li>{html.escape(line)}</li>\n" for line in lines) + "</ul>\n"


def page(con, path, today):
    if path == "/":
        rows = con.execute(TOOLS)
        return 200, listing("Tools", [f"{r['name']}, shelf {r['shelf']}{', out' * r['gone']}" for r in rows])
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
