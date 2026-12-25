"""drive.py OUT [WxH] -- COMMAND... : runs the viewer in a terminal line, plays keys from standard input, measures each answer, draws the screen as a picture.
Lines of the script: 'key TEXT' (with \\x1b and so on), 'until TEXT', 'pic NAME', 'show', 'wait SECONDS'."""
import codecs, fcntl, html, os, pty, re, select, struct, sys, termios, time
out, size = sys.argv[1], sys.argv[2]; W, H = map(int, size.split("x")); cmd = sys.argv[sys.argv.index("--") + 1:]
pid, fd = pty.fork()
if pid == 0: time.sleep(.2); os.environ["TERM"] = "xterm-256color"; os.execv(cmd[0], cmd)
fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", H, W, 0, 0)); rows, buf, bytes_ = {}, "", 0; decode = codecs.getincrementaldecoder("utf-8")("ignore").decode
def feed(t):
    global buf, bytes_
    end = time.time() + t; got = False
    while time.time() < end:
        if not select.select([fd], [], [], min(.01, max(0, end - time.time())))[0]: continue
        try: data = os.read(fd, 1 << 18)
        except OSError: break
        bytes_ += len(data); buf += decode(data)
        while (i := buf.find("\x1b[?2026l")) >= 0:
            frame, buf = buf[:i], buf[i + 8:]; got = True
            for part in re.split(r"(?=\x1b\[\d+H)", frame.split("\x1b[?2026h")[-1]):
                if m := re.match(r"\x1b\[(\d+)H", part): rows[int(m[1])] = part[m.end():]
        if got: break
    return got
plain = lambda s: re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", s)
screen = lambda: "\n".join(plain(rows.get(y, "")) for y in range(1, H + 1))
def page():
    lines = []
    for y in range(1, H + 1):
        f = b = None; bold = False; o = ""
        for part in re.split(r"(\x1b\[[0-9;?]*[A-Za-z])", rows.get(y, "")):
            if m := re.match(r"\x1b\[(\d+);38;2;(\d+);(\d+);(\d+);(?:48;2;(\d+);(\d+);(\d+)m|49m)", part): bold = m[1] == "1"; f = f"rgb({m[2]},{m[3]},{m[4]})"; b = f"rgb({m[5]},{m[6]},{m[7]})" if m[5] else None
            elif part.startswith("\x1b"): f = b = None
            else: o += f'<span style="color:{f or "#ddd"};background:{b or "transparent"};font-weight:{700 if bold else 400}">{html.escape(part)}</span>'
        lines.append(o)
    return f'<body style="background:#0a0612;margin:10px"><pre style="font:14px/19px Menlo;margin:0">' + "\n".join(lines)
pics = []; last = time.time(); feed(1)
for step in sys.stdin.read().splitlines():
    what, _, arg = step.partition(" ")
    if what == "key":
        keys = arg.encode().decode("unicode_escape"); 
        for k in ([keys] if keys.startswith("\x1b") else keys): last = time.time(); os.write(fd, k.encode("latin1")); time.sleep(.045) if len(keys) > 1 and not keys.startswith("\x1b") else None
        feed(1); print(f"{(time.time() - last) * 1000:5.0f} ms to the next picture after {arg!r}")
    elif what == "until":
        while arg not in screen():
            if time.time() - last > 60: print("NEVER", arg); print(screen()); break
            feed(.2)
        print(f"{(time.time() - last) * 1000:5.0f} ms until {arg!r}")
    elif what == "wait": feed_until = time.time() + float(arg); [feed(.05) for _ in iter(lambda: time.time() < feed_until, False)]
    elif what == "pic": feed(.15); pics.append((arg, page()))
    elif what == "show": print(screen())
    elif what == "hold":   # a key held down: how many pictures a second
        n, k = arg.split(); began = time.time(); count = 0
        for _ in range(int(n)): os.write(fd, k.encode().decode("unicode_escape").encode()); count += feed(.05)
        print(f"{count} pictures in {time.time() - began:.2f} s for {n} keys")
print("widest", max(sum(2 if ord(c) > 0x1100 and __import__('unicodedata').east_asian_width(c) in "WF" else 1 for c in l) for l in screen().split("\n")), "of", W, "| bytes", bytes_)
os.write(fd, b"\x03"); began = time.time()
while time.time() - began < 5:
    feed(.05); done = os.waitpid(pid, os.WNOHANG)
    if done[0]: print("ended", done[1]); break
else: print("DID NOT END"); os.kill(pid, 9)
if pics:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(); g = b.new_page(viewport={"width": int(W * 8.43 + 20), "height": H * 19 + 20})
        for name, content in pics: g.set_content(content); g.screenshot(path=f"{out}-{name}.png")
        b.close()
