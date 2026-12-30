# Architecture

These files are the architecture as it is now, one per area, and the single source of truth. Read them first. A change that alters a decision edits its file in the same change, and git has the history. Where a file and the code disagree, the code wins and the file is fixed.

phossil shows what coding agents did on one machine. `sessions` is a terminal program that indexes the session files of Claude Code, Codex and Copilot, and finds, shows and counts what is in them, on screen or as JSON. The friction skill is a page of instructions with which an agent reads the sessions of one project and names what keeps going wrong. `friction` is an older program that counts by fixed rules, and the checks use it as a second opinion.

| File | Covers |
|---|---|
| [viewer.md](viewer.md) | The program `sessions`: readers, index, search, screens, what it may touch |
| [friction.md](friction.md) | The friction skill, and `friction`, the program of version 1 |
| [checks.md](checks.md) | Who decides what is right, the made-up sessions and the copied sets |

## What runs

One process at a time, with no server and no background process. `sessions` writes one file, its index, `~/Library/Caches/agent-sessions/index.db`, and the stars in `~/.config/agent-sessions/stars`. `friction` writes nothing. Neither opens a connection.

## How to run it

`make` lists all commands. The ones to know:

```sh
make build          # build the viewer, needs Rust
make try-demo       # write made-up sessions to tmp/guide
make try            # the viewer on the made-up sessions
make sessions       # the viewer on your own sessions
make lint           # forbidden imports in src/, ruff, and clippy for the viewer
make test           # the checks of version 1
make check-viewer   # the checks of the viewer
make holdout        # the checks written apart from the code
make test-readers   # the tests in Rust, of the reader crate and the viewer
make test-all       # the four sets of checks above, with one count at the end
make check          # lint, then test-all
make film           # draw docs/film.svg and docs/film-commands.svg again
```

`make test` and `make holdout` need macOS, `jq` and `ccusage`. `make check-live` reads real sessions and prints only names of comparisons and equal or not.

## Where things are

| Folder | What is in it |
|---|---|
| `viewer/` | the crate `sessions`, and `viewer/checks/`, its checks in Python |
| `viewer/readers/` | a copy of the crate `agent-data-readers` |
| `skills/friction/` | the skill and its small script |
| `src/friction/` | version 1, in Python with the standard library only |
| `tests/` | the checks of version 1, and two copied sets of sessions with answer keys |
| `holdout/` | checks and three sets of sessions that the builders of version 1 never saw |
| `docs/` | the guide's made-up sessions, the pictures and films with their scripts, decisions and reports |
| `.github/adrs/` | the design records of the two rounds of work: research, spikes, measurements, plans |
