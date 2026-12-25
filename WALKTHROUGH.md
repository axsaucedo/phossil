# Walkthrough

## What it is

`friction` reads the session files that Claude Code, Copilot and Codex keep on your Mac and shows where work goes wrong: what fails again and again, what is refused, what the agents wait for, and what you had to correct. It is for one person who runs many agents and wants to know what to fix first. It counts by fixed rules and uses no model. The counts are checked against ccusage and `jq`, and the groups against published answer keys, where they score a modest 6 of 16.

## How it is built

![Session files of three agents flow through three readers, one set of rules and the tables to a page or JSON, all inside a sandbox](docs/walkthrough/00-architecture.svg)

*A diagram, drawn by hand from the code.*

Each agent has its own reader, which turns its files into the same small records: calls, answers with tokens, and events from you. `rules.py` gives each call a target such as `make lint`, a symptom and its signals. `tables.py` counts and groups them. `cli.py` prints a page or JSON.

State lives only in the agents' own session files. The tool stores nothing and reads them again each time. A group keeps the file and line of its evidence, not the text, and `show --text` goes back there.

macOS runs it in a sandbox that refuses the network and every file write. There is no database, no background process, no model and no Python package to install, on purpose.

## Set up

You need macOS with `make`, `git`, Python 3 (checked with 3.`jq` and `ccusage` (checked with 20.0.46) are needed for steps 10, 12 and 15 only. This Mac has them all.

```sh
git clone git@github.com:axsaucedo/friction-miner.git   # 3 seconds
cd friction-miner
make setup                                              # under a second, says what is missing and installs nothing
make demo                                               # under a second, writes made-up sessions to tmp/demo
```

There is nothing to build. `make demo` ends with `20 made-up session files are in tmp/demo`. They tell of two invented projects, a bakery shop and a lighthouse log.

## Feature tour

Run every command from the root of the repository. Each takes about a second, but for the last. All of them read only `tmp/demo`, never your own sessions. Most end with a note that 1 record could not be read. That is on purpose: one file has a line that was cut off, as after a crash.


