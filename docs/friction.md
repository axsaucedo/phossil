# friction, version 1

This program is frozen. The viewer `sessions` took its place, and the checks of the viewer run it as a second opinion on the counts. It still works as described here.

Your coding agents write down everything they do. This tool reads those files for Claude Code, Copilot and Codex, and shows where the work goes wrong: which commands fail again and again, what is refused, what the agents wait for, and what you had to correct. It counts by fixed rules, reads only, and keeps nothing.

It needs macOS, make and Python 3; it is checked with 3.13. `make setup` says what is missing. Start with one page about the last 14 days:

```sh
make run ARGS="report"
```

The top of such a page, from made-up sessions:

```text
report, 2026-01-05 to 2026-01-18
17 main sessions and 1 subagents: 56 calls, 23 failed, 1 refused

What goes wrong, in most sessions first
id        kind   target     sessions  events  tokens  signals                 causes
a00a5fb3  shell  make new          8       9      90  failed 9                exit code only 9
3526fbc4  shell  make test         7      13     117  failed 12, streak 1     exit code only 12
ea6a6bd5  edit   shop/a.py         1       2       0  refused 1, corrected 1  -
```

To try every feature on made-up sessions first, follow [WALKTHROUGH.md](../WALKTHROUGH.md).

## Commands

| Example | What it shows |
|---|---|
| `make run ARGS="report --days 7"` | one page about everything below |
| `make run ARGS="groups --signal failed"` | what goes wrong, by command or file, in most sessions first |
| `make run ARGS="show a00a5fb3 --text"` | each place behind a group, by its id, with the text of the session |
| `make run ARGS="compare --before 2026-01-05..2026-01-11 --after 2026-01-12..2026-01-18"` | whether a group shows in more or fewer of 100 sessions than before |
| `make run ARGS="waiting --agent claude"` | hours of waiting, by kind |
| `make run ARGS="refusals"` | which tools were refused, and by whom |
| `make run ARGS="calls --project shop"` | calls by tool and week, and how they ended |
| `make run ARGS="tokens --since 2026-01-05 --until 2026-01-11"` | tokens by day |
| `make run ARGS="sessions --json"` | every session with its file |

All but `compare` take a period: `--days N`, or `--since` and `--until`. All take `--agent`, `--project`, `--home` and `--json`.

## Words

- **failed**: the call ran and ended with an error.
- **refused**: a rule, a classifier or you said no, so the call did not run.
- **streak**: three or more failures of one tool in one session, with no success between.
- **waiting**: the agent sleeps, polls, or waits for a subagent or for you.
- **corrected**: your next message says that the agent got it wrong.
- **masked**: a command that is not marked as failed, though its output says FAIL or shows a crash.

## What it can't tell

- Why something failed. A cause such as `timeout` is a label for the symptom.
- Whether you or a program typed a correction or caused a stop. Both counts are upper bounds.
- What a group really cost. An answer's tokens are split equally over its calls, which is an estimate.
- How most Codex calls ended. Codex marks only its commands. The rest is counted as unmarked.
- Anything in sessions that the agents have deleted.

## Privacy

Nothing leaves your machine and nothing is written. `make run` starts the program in a macOS sandbox that refuses the network and every file write. Text of a session is printed only by `show --text`; if an agent runs that for you, its model sees the text. Everything else shows counts, names of tools, projects, commands and files, and places in session files.

`make test` checks this. It tries to connect and to write inside the same sandbox and must fail, and it plants marker words in made-up sessions and looks for them in the output of every command. `make lint` refuses code that could open a connection or start a program. `make check-live` compares the counts on your own sessions with ccusage and jq, and prints only names of comparisons and equal or not.

The design is in [.github/adrs/001-friction-miner/](../.github/adrs/001-friction-miner/). What was decided on the way is in [DECISIONS.md](DECISIONS.md), and the account of the first round in [REPORT.md](REPORT.md).
