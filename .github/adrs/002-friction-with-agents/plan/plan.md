# Plan: the viewer, end to end

2026-12-25. The owner asked for the MVP without another stop. The decisions are in [the ADRs](../adrs/). The bar is what AgentsView provides, and smooth.

1. **Split `agent_data`.** A crate for reading, used by the extension and the viewer. One pass over a file gives all. Its own tests stay green.
2. **The index.** SQLite, newest first, only what is new, several readers. Measured on all of the owner's history, times and counts only.
3. **The pane.** List and search, reader, usage and insights, live panes of ph.
4. **The command line.** `find`, `show`, `usage` with JSON, export to Markdown.
5. **Checks that drive the real program** in a terminal line, on made-up sessions with known answers, and against version 1, ccusage and the files themselves.
6. **A fresh worker tries to break it.** What it finds is mended.
7. **README, install, the skill's sentence, a report** with the list of AgentsView's features ticked off.

## What AgentsView provides, and what this build aims at

| Feature | Here |
|---|---|
| Sessions of all agents, newest first, with helpers under them | yes |
| Filter by project, agent, date | yes |
| Search in all that was said, run and printed, while typing | yes |
| Read a session folded, search in it, jump to messages and failures | yes |
| Tokens and cost by day, project, model and agent | yes |
| When you work, top sessions, projects, tools, failures | yes |
| Updates by itself while agents work | yes |
| Go on with a session | yes, through ph or the agent's own command |
| Star a session | yes |
| Export a session | yes, as Markdown |
| JSON on the command line for agents | yes |
| Which sessions touched a file | yes, by search |
| Search by meaning, recalled knowledge, written insights | no: they need a model |
| Quality grades and friction log | no: they misled in round 1. The skill does this |
| Other machines, sharing, secret scan, dozens of other agents | no |

**Done when** he opens it with one command on his real sessions, the checks pass, and the report says what is missing.
