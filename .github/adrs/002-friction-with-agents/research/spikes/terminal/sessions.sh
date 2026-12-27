#!/bin/sh
# sessions.sh [small] : the viewer in this pane, on made-up sessions, with three fake agents in a ph of its own. Ctrl-C ends it all.
here=$(dirname "$0"); root=$(git -C "$here" rev-parse --path-format=absolute --git-common-dir); T=${root%/.git}/tmp/trials
py=../agent_data_duckdb/examples/tui/.venv/bin/python3; ext=$T/term/after/agent_data.duckdb_extension
home=$T/homes/agentsview-big; db=$T/term/demo.duckdb
if [ "$1" = small ] || [ ! -d "$home" ]; then home=$T/term/small; db=$T/term/small.duckdb; [ -d "$home" ] || $py "$here/../viewer/make_archive.py" "$home" 0.05; fi
[ -f "$ext" ] || { echo "The extension is not built: $ext"; exit 1; }
[ -f "$db" ] || { echo "Reading the made-up sessions for the first time ..."; $py -c "import sys; sys.dont_write_bytecode = True; sys.path.insert(0, '$here'); from store import Store; print(Store('$db', '$home', ['/work/own'], '$ext').refresh(), 'files')"; }
mkdir -p "$T/lv"; $py "$here/live.py" "$T/lv" "$home" "$db" >/dev/null 2>&1 & live=$!
trap 'kill $live 2>/dev/null; wait 2>/dev/null' EXIT; sleep 3
$py "$here/view.py" "$home" /work/own --db "$db" --ext "$ext" --ph "$T/lv/ph"
