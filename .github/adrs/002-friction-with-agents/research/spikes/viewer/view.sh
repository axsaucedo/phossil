#!/bin/sh
# view.sh [small] : the viewer on made-up sessions, in the browser. Ctrl-C ends it. The large archive is used if it is there.
here=$(dirname "$0"); repo=$(git -C "$here" rev-parse --path-format=absolute --git-common-dir); T=${repo%/.git}/tmp/trials; py=~/.pyenv/versions/3.13.6/bin/python3
size=big; [ "$1" = small ] || [ ! -d "$T/homes/agentsview-big" ] && size=small
if [ ! -d "$T/homes/agentsview-$size" ]; then $py "$here/make_archive.py" "$T/homes/agentsview-small" 0.05; fi
mkdir -p "$T/homes/agentsview-$size-repo"
"$T/sb" agentsview $size agentsview serve --no-browser --no-update-check --port 18250 >"$T/view/serve.log" 2>&1 & a=$!
$py "$here/neon.py" 18251 18250 & b=$!
trap 'kill $a $b 2>/dev/null; wait 2>/dev/null; echo ended' EXIT; trap 'exit 0' INT TERM
until /usr/bin/curl -s -o /dev/null http://127.0.0.1:18250/api/v1/stats; do sleep 0.3; kill -0 $a 2>/dev/null || { tail -3 "$T/view/serve.log"; exit 1; }; done
echo "The viewer: http://127.0.0.1:18251   (Ctrl-C ends it)"
echo "Search in a pane beside it: $py $here/pane.py"
[ -n "$NO_OPEN" ] || /usr/bin/open -g http://127.0.0.1:18251
wait $a
