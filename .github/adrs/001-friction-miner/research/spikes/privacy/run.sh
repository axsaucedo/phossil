#!/bin/sh
# Throwaway folders first, inside and outside. The real folders only inside, and only if the denial held.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
root=$(git -C "$here" rev-parse --show-toplevel)
mkdir -p "$root/tmp"
work=$(mktemp -d "$root/tmp/privacy.XXXXXX")
python3 -c '
import socket, sys
s = socket.create_server(("127.0.0.1", 0))
print(s.getsockname()[1], flush=True)
while True: s.accept()[0].close()
' > "$work/port" &
listener=$!
trap 'kill $listener; wait $listener 2>"$work/killed" || true; rm -r "$work"' EXIT
while [ ! -s "$work/port" ]; do sleep 0.2; done
port=$(cat "$work/port")

inside() {
    sandbox-exec -D CLAUDE="$1" -D CODEX="$2" -D COPILOT="$3" -f "$here/no-leak.sb" python3 "$here/probe.py" "$port" "$@"
}

mkdir "$work/a" "$work/b" "$work/c"
for d in a b c; do echo '{}' > "$work/$d/old.jsonl"; done
echo "== outside, throwaway"
python3 "$here/probe.py" "$port" "$work/a" "$work/b" "$work/c"
echo "== inside, throwaway"
inside "$work/a" "$work/b" "$work/c" | tee "$work/result"
[ "$(grep -c '^write folder[123] refused$' "$work/result")" = 3 ] || { echo "denial failed, real folders not tried"; exit 1; }
echo "== inside, real"
inside "$(realpath ~/.claude)" "$(realpath ~/.codex)" "$(realpath ~/.copilot)"
