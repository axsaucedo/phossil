# Findings of the third round

2026-12-25, run `2026-12-25-friction-agents`, 20:31 to 21:10 UTC, about 290,000 tokens in two workers.

**Yes, build it. A viewer of our own runs in a pane, and it is faster than AgentsView in nearly everything.** What makes it fast is your own DuckDB extension, after five small changes.

## Look at it

In a ph pane, best a wide one. Made-up sessions, as large as two of your weeks, with three fake agents that are live:

```sh
.github/adrs/002-friction-with-agents/research/spikes/terminal/sessions.sh
```

Type to search. Enter reads a session, tab shows the insights, escape goes back. Ctrl-C ends it and leaves nothing running. Things to try: type `pytest`, press enter, then `f` for the next failure.

## The seven questions

| | Question | Answer |
|---|---|---|
| 1 | What is there in the terminal? | **Not finished.** Nothing was run, since the downloads wait. By its own page fast-resume is the closest: it finds what was said and goes on with a session. It names no tool output and no insights |
| 2 | Which data layer? | **Your extension.** First read 10 to 16 s, against 68 s with version 1's readers and 189 s for AgentsView |
| 3 | Is it good to use? | Search answers while you type, the largest session opens in 5 ms, and a held key scrolls without lag. **Whether it feels right is yours to say** |
| 4 | Are the counts right? | **Yes, for all three agents,** the 306 failures of Codex too |
| 5 | Cells or canvas? | **Cells carry all of it:** list, reader and insights. The canvas is not tried. Starting the engine's program was not allowed while you were away |
| 6 | What does ph add? | **Who waits, with the question, on top of the list, and a jump to the pane.** ph's commands are enough |
| 7 | Is the mended skill as good? | **Yes.** 16 of 16, all 8 fixes, no wrong statement, graded blind |

The numbers, the comparison and the changes to the extension are in [the spike note](spikes/2-terminal-viewer.md).

## What it adds to ph, and does not repeat

`ph find` finds a session by its title and by what you typed, for Claude Code and Codex, and goes on with it. The viewer uses `ph open` for that. It adds what the agents ran and what came back, helper sessions, Copilot, reading a session, and the insights.

## Where it falls short

- **A word in the middle of a long output is not found.** Only the first and last 1,500 characters are searched.
- **One viewer at a time.** DuckDB lets one program have the file.
- **1.6 GB of memory** for the seconds of the first read.
- **Whether you typed a message or a program sent it** is guessed for Claude Code. The extension does not say it yet.
- **All of your history** is about six times this archive. Reading it took half a minute for the counts alone. The search over all of it is not measured.

## Who did what

**I ran** the extension, the index, the viewer and the live test in a ph of my own, and wrote the changes. **Workers reported** the run of the skill and its grade. **Nobody ran** the viewer on your real sessions or in your ph, `ph open` from it, the terminal tools that wait for a download, the canvas, or a normal build of the extension.

## What waits for your yes

- The four terminal tools and the crates, in [the proposal](proposed-research-round-3.md).
- The canvas. This draws all sessions on a time line and has never been run:

```sh
../engine-2d/tmp/target/release/stage run ../agent_data_duckdb/examples/tui/.venv/bin/python3 .github/adrs/002-friction-with-agents/research/spikes/terminal/canvas.py tmp/trials/term/vbig.duckdb
```
