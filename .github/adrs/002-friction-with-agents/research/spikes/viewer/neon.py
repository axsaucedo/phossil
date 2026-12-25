"""neon.py PORT TARGET_PORT : AgentsView's own page with one stylesheet added. Its code stays as it is."""
import http.client, http.server, pathlib, sys
port, target = int(sys.argv[1]), int(sys.argv[2])
css = pathlib.Path(__file__).with_name("neon.css")
class Page(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, *a): pass
    def go(self):
        n = int(self.headers.get("Content-Length") or 0); body = self.rfile.read(n) if n else None
        c = http.client.HTTPConnection("127.0.0.1", target)
        # It checks who asks by Host and Origin, so both name the page behind this one.
        head = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "origin", "referer", "accept-encoding", "connection")}
        if self.headers.get("Origin"): head["Origin"] = f"http://127.0.0.1:{target}"
        c.request(self.command, self.path, body, head); r = c.getresponse()
        html = "text/html" in (r.getheader("Content-Type") or "")
        self.send_response(r.status)
        for k, v in r.getheaders():
            if k.lower() not in ("content-length", "transfer-encoding", "connection") and not (html and k.lower() == "content-security-policy"): self.send_header(k, v)
        if html:
            data = r.read().replace(b"</head>", b"<style>" + css.read_bytes() + b"</style></head>")
            self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
        else:
            self.send_header("Connection", "close"); self.end_headers(); self.close_connection = True
            while data := r.read1(65536): self.wfile.write(data); self.wfile.flush()   # events arrive one by one
        c.close()
    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = go
    def handle(self):
        try: super().handle()
        except (BrokenPipeError, ConnectionResetError): pass
http.server.ThreadingHTTPServer(("127.0.0.1", port), Page).serve_forever()
