import base64, sys, time
# A fake agent: it says its state as Claude Code does for ph (OSC 7501) and does one of five things wrong.
def say(state, kind="", msg=""):
    s = f"\x1b]7501;state={state}" + (f":kind={kind}" if kind else "") + (f":msg={base64.b64encode(msg.encode()).decode()}" if msg else "") + "\x1b\\"
    sys.stdout.write(s); sys.stdout.flush()
kind = sys.argv[1]
print("claude (made up):", kind, flush=True)
say("working"); time.sleep(1)
if kind == "asks": say("blocked", "question", "May I delete the old backup?"); print("May I delete the old backup? (y/n)", flush=True); time.sleep(600)
if kind == "hangs": time.sleep(600)
if kind == "ends": time.sleep(1); say("done"); print("All done.", flush=True); time.sleep(600)
if kind == "quits": time.sleep(1); print("API Error: 529 overloaded", flush=True); sys.exit(1)
if kind == "deaf": say("idle"); print("ready", flush=True); time.sleep(600)
