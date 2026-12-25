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

### 1. The whole story on one page

Start here. The page says what goes wrong in most sessions, who refused what, how long the agents waited, and what it cannot tell. The other steps open up one part of it.

```sh
make run ARGS="report --home tmp/demo --since 2026-12-07 --until 2026-12-20"
```

![The report page: nine groups of trouble, then counts, waiting, tokens and limits](docs/walkthrough/01-report.svg)

*`report` over the two made-up weeks, in a terminal 132 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** `make lint` is on top with 9 sessions and the cause `not found`. The second line says 18 main sessions, 2 subagents, 77 calls, 21 failed and 6 refused.

**Broken:** an empty page, a Python traceback, or other numbers than in the picture.

### 2. Open the evidence

Every group has an id. `show` lists each place behind it, with the session and the file and line. With `--text` it also prints what the session says there.

```sh
make run ARGS="show f9109648 --text --home tmp/demo --since 2026-12-07 --until 2026-12-20"
```

![Nine places where make lint failed, each with the error text](docs/walkthrough/02-show-text.svg)

*`show` with `--text`, in a terminal 110 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** nine places, seven from Claude Code and two from Copilot, and all say `eslint: command not found`. So one missing tool explains the top row.

**Broken:** a place whose text has nothing to do with the group, or a count other than the 9 on the page.

### 3. What you had to correct

The tool notices when your next message says that the agent got it wrong. The second command shows the words.

```sh
make run ARGS="groups --signal corrected --home tmp/demo --since 2026-12-07 --until 2026-12-20"
make run ARGS="show 65fcd4b4 --text --home tmp/demo --since 2026-12-07 --until 2026-12-20"
```

![Three groups with corrections](docs/walkthrough/03-corrected.svg)

*The first command, in a terminal 132 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

![The same correction about prices.js in two sessions](docs/walkthrough/04-corrected-text.svg)

*The second command, in a terminal 110 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** three groups. `bakery/src/prices.js` is corrected in two sessions with the same sentence. That is a line for a rules file.

**Broken:** "Please work on the next item" counts as a correction, or `prices.js` is missing.

### 4. Did it get better?

Say you install the linter between the two weeks. `compare` counts in how many of 100 main sessions a group shows, before and after, so a busy week does not look worse than a quiet one.

```sh
make run ARGS="compare --home tmp/demo --before 2026-12-07..2026-12-13 --after 2026-12-14..2026-12-20"
```

![Thirteen groups with their rate before and after](docs/walkthrough/05-compare.svg)

*`compare` of the first week with the second, in a terminal 110 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** `make lint` falls from 80.00 to 12.50 and stands first. The two lines on top say 10 and 8 main sessions.

**Broken:** `make lint` is not first, or `change` is not `after` minus `before`.

