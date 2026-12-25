"""A terminal line with a program in it: keys go in, and what stands on the screen comes out. For checks, and for pictures."""
import codecs, fcntl, os, pty, re, select, signal, struct, termios, time, unicodedata

class Pane:
    def __init__(self, command, size=(150, 42), env=None):
        self.w, self.h = size; self.cells, self.raw, self.at, self.left = {}, "", (1, 1), ""; self.decode = codecs.getincrementaldecoder("utf-8")("replace").decode; self.pictures = 0
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            time.sleep(0.15)   # until the size is set
            os.execve(command[0], command, {**{k: v for k, v in os.environ.items() if k in ("HOME", "PATH", "LANG", "TMPDIR")}, "TERM": "xterm-256color", **(env or {})})
        self.resize(*size)

    def resize(self, w, h):
        self.w, self.h = w, h; fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", h, w, 0, 0))

    def feed(self, seconds):
        """Reads for so long, or until a picture is whole."""
        end = time.time() + seconds
        while (left := end - time.time()) > 0:
            if not select.select([self.fd], [], [], min(left, 0.01))[0]: continue
            try: data = os.read(self.fd, 1 << 18)
            except OSError: return False
            if not data: return False
            text = self.decode(data); self.raw += text; self.take(self.left + text)
            if "\x1b[?2026l" in text[-40:]: self.pictures += 1; return True
        return False

    def take(self, text):
        """Just enough of a terminal for a program that places every line and writes no wider than the pane."""
        self.left = ""
        for part in re.finditer(r"\x1b\[([0-9;?<]*)([A-Za-z~])|\x1b\[[0-9;?<]*$|\x1b[^\[]?|[^\x1b]", text):
            t = part[0]; y, x = self.at
            if t.startswith("\x1b"):
                if part[2] is None and part.end() == len(text): self.left = t; continue
                if part[2] == "H": n = [int(v or 1) for v in part[1].split(";")] + [1]; self.at = (n[0], n[1] if ";" in part[1] else 1)
                elif part[2] == "K": [self.cells.pop((y, k), None) for k in range(x, 1000)]
                elif part[2] == "J": self.cells.clear()
                elif part[2] == "m": self.style = part[1]
            elif t == "\r": self.at = (y, 1)
            elif t == "\n": self.at = (y + 1, x)
            else:
                wide = 0 if unicodedata.combining(t) else 2 if unicodedata.east_asian_width(t) in "WF" else 1
                self.cells[y, x] = (t, getattr(self, "style", "")); self.at = (y, x + wide)

    def line(self, y):
        row = {x: c[0] for (yy, x), c in self.cells.items() if yy == y}; out, x = "", 1
        while x <= max(row, default=0): c = row.get(x, " "); out += c; x += 2 if unicodedata.east_asian_width(c) in "WF" else 1
        return out

    def screen(self): return "\n".join(self.line(y) for y in range(1, self.h + 1))
    def widest(self): return max((x + (1 if unicodedata.east_asian_width(c[0]) in "WF" else 0) for (y, x), c in self.cells.items()), default=0)

    def key(self, keys, wait=0.5):
        """Sends a key, or text letter by letter. Gives the seconds from the last one to the next picture."""
        for k in [keys] if keys.startswith("\x1b") or len(keys) == 1 else list(keys): began = time.time(); os.write(self.fd, k.encode()); time.sleep(0.02) if len(keys) > 1 and not keys.startswith("\x1b") else None
        self.feed(wait); return time.time() - began

    def until(self, wanted, seconds=20):
        """Waits until a text, or what a function asks for, is on the screen."""
        end = time.time() + seconds; test = wanted if callable(wanted) else lambda s: wanted in s
        while not test(self.screen()):
            if time.time() > end: raise AssertionError(f"never on the screen: {wanted}\n{self.screen()}")
            self.feed(0.1)
        return self

    def settle(self, seconds=0.3):
        end = time.time() + seconds
        while time.time() < end: self.feed(0.05)
        return self

    def end(self, keys="\x03", seconds=5):
        if keys: os.write(self.fd, keys.encode())
        end = time.time() + seconds
        while time.time() < end:
            self.feed(0.05); done = os.waitpid(self.pid, os.WNOHANG)
            if done[0]: os.close(self.fd); return done[1]
        os.kill(self.pid, signal.SIGKILL); os.waitpid(self.pid, 0); raise AssertionError("it did not end")
