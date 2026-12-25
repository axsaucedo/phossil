#!/usr/bin/env python3
"""Stands where a tool expects the 'claude' program. It is not claude.
Each call becomes a file in $HOME/mailbox: NNN.prompt.md. The answer is read from NNN.answer.txt, written by a subagent."""
import json, os, sys, time, pathlib
if "--version" in sys.argv:
    print("2.9.9 (mailbox)"); sys.exit(0)
box = pathlib.Path(os.environ["HOME"]) / "mailbox"
box.mkdir(exist_ok=True)
text = "" if sys.stdin.isatty() else sys.stdin.read()
args = sys.argv[1:]
system = args[args.index("--system-prompt") + 1] if "--system-prompt" in args else ""
if not text:
    text = args[-1]
n = len(list(box.glob("*.prompt.md"))) + 1
(box / f"{n:03}.tmp").write_text((f"SYSTEM: {system}\n\n" if system else "") + text)
(box / f"{n:03}.tmp").rename(box / f"{n:03}.prompt.md")
answer = box / f"{n:03}.answer.txt"
end = time.time() + 285
while not answer.exists():
    if time.time() > end:
        print("no answer in time", file=sys.stderr); sys.exit(1)
    time.sleep(0.5)
time.sleep(0.3)
result = answer.read_text()
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": result, "duration_ms": 1, "num_turns": 1, "total_cost_usd": 0,
  "usage": {"input_tokens": len(text) // 4, "output_tokens": len(result) // 4, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}}))
