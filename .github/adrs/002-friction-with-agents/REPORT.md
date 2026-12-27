# Report: the viewer

Run `2026-12-25-friction-agents`, 25 December 2026. The viewer works end to end on your real sessions. It is one program, `sessions`, in Rust, and it runs in any terminal pane.

![A search over made-up sessions](../../../docs/pictures/search.png)

## Against AgentsView

| What AgentsView provides | Here |
|---|---|
| Sessions of all agents, newest first, helpers under them | yes, for Claude Code, Codex and Copilot |
| Filter by project, agent, date | yes, typed into the same box |
| Search in all that was said, run and printed, while typing | yes, also in what was written into files |
| Read a session folded, find in it, jump to messages and failures | yes |
| Tokens and cost by day, project, model, agent | yes |
| When you work, top sessions, projects, tools, failures | yes, and what waits |
| Updates while agents work | yes, within a few seconds |
| Go on with a session | yes, through ph. Without ph it shows the command |
| Star a session | yes |
| Export | yes, as Markdown |
| JSON for agents | yes, for find, show, usage and index |
| Which sessions touched a file | yes, by searching its name |
| Live panes of ph, with the question of a blocked agent on top | yes. AgentsView has none of this |
| Its list of dozens of other agents | **missing**. Cursor, Gemini and Grok are the next ones, since `agent_data` reads their messages already |
| Search by meaning, written insights, recalled knowledge | **missing**. They need a model. The friction skill covers "why does this go wrong" |
| Quality grades | **left out**. They misled in round 1 |
| Other machines, sharing a session, a scan for secrets | **missing** |

## Is it smooth, and is it right?

On your whole history, an archive of tens of thousands of files and tens of GB, only times and counts were taken: a key takes 4 to 8 ms, a search 4 to 67 ms, opening a session 0.1 s, insights 0.2 s, and the program needs about 150 MB. The first screen after a restart of the Mac takes up to 5 s. The index is a few GB and is already made.

- **Tokens** are within 0.005% of ccusage on your real files. **Dollars** are not: ccusage 'offline' knows no price for Opus 5.6, Fable 5.2 and Sonnet 5.6 and counts them as nothing. For the models it does know, both agree.
- **Calls and failures** equal version 1 on made-up sessions, as long as records are of the common kind. The viewer sees more than version 1 since today: Codex failures told only in the output, and Copilot refusals that version 1 counts twice. On real files the two are not compared again.
- **34 checks** drive the real program in a terminal line. Of these, 13 compare with the session files, 3 with another program run live, 3 with the system, 1 with a published price list, and 14 only with our own rule.
- **A fresh worker** tried to break it and found 33 things, some serious: one damaged date stopped all reading, and a name in a session file could steer the terminal. 29 are mended and most have a check.

## Known and left

- The time of day and the day of a call are those of the time zone in which the index was made.
- A search for "cafe" finds "café" but does not light it up. The part of an output after its 2,000th line is found but not shown there. The viewer says how to see all of it.
- The list counts a word that is still being typed with all its endings, the command line counts whole words, so the two can differ.
- "Asleep" and "waiting" go by the words of a command, so they are a good guess.

## What waits for you

1. **`agent_data`.** The readers are on the branch `viewer-reads` in `../agent_data_duckdb/.github/worktrees/viewer-reads`. It is not pushed. The viewer builds from that folder, so it must stay until you say how to publish it: push the branch, open a pull request, or keep it local.
2. **A download**, only for the normal build of the DuckDB extension: `cargo update --workspace` once, for its lock file. The viewer needs none.
3. **Whether `sessions` goes into your path.** `make install` puts it into `~/.local/bin`.
