# Spike: our own viewer in the terminal, on the owner's extension

Run on 2026-12-25 on made-up sessions: 896 files, 135,579 calls, 6.2 GB. The machine was under a load of 20 to 85 on 10 cores, so a quiet Mac is faster. The files are in [terminal/](terminal/).

## Against AgentsView, on the same files

| | AgentsView 0.53.0 | Our viewer |
|---|---|---|
| First read | 189 s | 10 to 16 s |
| Read again, nothing new | 0.1 s | 0.04 to 0.2 s |
| Index on disk | 2.95 GB | 0.12 GB |
| Search in what was said | 1 to 3 ms | 1 ms |
| Search in tool output | 17 to 150 ms | first finds 40 to 50 ms, all of it 0.3 to 0.7 s |
| Open the largest session | 1.1 s | 5 ms |
| A key to the next picture | not measured | 2 to 60 ms |
| Most memory while reading | 0.6 GB | 1.6 GB |
| Failures of Codex, of 306 | 0 | 306 |
| Waiting, refusals by whom | no | yes |

It reads 124,000 of the calls, since the made-up private folders are not on the list. AgentsView read all of them.

**Ours keeps less.** Of an output over 3,000 characters it keeps the first and the last 1,500. A word in the middle of a long output is not found. The reader shows the output whole, from the session's own file. AgentsView keeps and finds everything.

## Which data layer

| | `agent_data` with DuckDB | Version 1's readers with SQLite |
|---|---|---|
| First read | 10 to 16 s | 68 s |
| Search in tool output | 40 ms to 0.7 s, any part of a word | under 40 ms, whole words and beginnings |
| Index | 0.12 GB | 0.29 GB |
| Counts for the insights | one line of SQL each | SQL too |
| Two viewers at once | no: one process has the file | yes |

DuckDB has no index for text that grows with the data, so a search reads the column. It starts with the newest 15,000 calls, and that is why the first finds come at once. With all of his history, which is many times larger, the last finds will take seconds. I did not measure that.

## What the extension needed

It is on the branch `viewer-reads` in `../agent_data_duckdb`, five commits, not pushed. All 24 test files pass, three of them new.

| Change | Why |
|---|---|
| `read_calls()` | Tool output, failures and refusals were not in it, and only the first call of a message was |
| `read_usage()` | No tokens for Codex, almost none for Copilot. Those of Claude Code were counted again for each part of an answer |
| `folders` | Keeps other folders out while reading, not afterwards |
| `changed_since` | An index can read only what is new |
| Several files at once | 6.2 GB took 6.0 s for Claude Code alone, now 2.1 s for all three |
| Messages typed while the agent works | They came out as parse errors |
| Records of unknown kinds | Also parse errors. They keep their kind now |

His own terminal example gets faster by this alone: the session list from 15.2 to 2.7 s, the largest session from 6.9 to 1.3 s.

**A thing to know before a release:** `read_conversations()` now gives its rows in no fixed order, and unknown records have other names. I built it against a small stand-in for the `duckdb` crate, since the crate is not on this Mac. A normal build is still to be done.

## On his real files

Counts by agent only, no text read by anyone and nothing kept. The three functions read all of his history. This found a fault that the made-up sessions could not show: Claude Code also stores what it sent to the model, and `read_calls` counted those calls twice. After the mend, nearly all calls of Claude Code have an end, and nearly all lines can be read. For Codex, most calls do not say how they ended, because Codex does not write it for calls that are no command.

## ph

In a ph of my own with three fake agents, `ph ls --json` gives the session of each pane. The viewer shows who waits, with the question, puts it on top, and ctrl-o moves the focus to its pane. I tried that. Going on with a past session uses `ph open`, and I did not try that.
