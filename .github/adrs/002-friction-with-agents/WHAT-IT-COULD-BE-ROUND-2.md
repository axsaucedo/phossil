# What it could be, round 2

> **Not approved, 2026-12-25.** The owner wants the viewer in the terminal, in ph, and not a page in a browser. The numbers on AgentsView stay as the measure. See [the third round](research/proposed-research-round-3.md).

One page, 2026-12-25. The decisions are in [adrs/proposed-adrs-round-2.md](adrs/proposed-adrs-round-2.md).

## In five sentences

You open one page in the browser, in purple neon, and see your sessions of Claude Code, Codex and Copilot. It is AgentsView, with your look on top and only the folders you list. You search them, open one, and see what they cost and when you work. When you wonder why something keeps going wrong in a project, you ask any agent to run the friction skill on it. It writes one report with the causes and an exact change for each.

## What you see and do

1. **You open the page.** The first screen has the sessions at the left and the facts beside them: how many, by project, by day and hour, and the longest.
2. **You press Cmd-K and type.** The sessions that hold those words appear while you type.
3. **You open a session** and read it: your words, the agent's, and each call folded to one line. Its helpers stand under it.
4. **You look at Usage** for tokens and cost by project, model and agent.
5. **You ask an agent:** "What keeps going wrong in this project? The last two weeks." Two to three minutes later there is a report. Nothing changes until you say which findings to act on.

Steps 1 to 4 run today on made-up sessions, and so does step 5 with a Claude agent:

```sh
.github/adrs/002-friction-with-agents/research/spikes/viewer/view.sh
```

## What is whose

| Part | Who makes it | Size |
|---|---|---|
| Reading, search, pages, counts | AgentsView | theirs, free to use (MIT) |
| The look | we | 15 lines of style, a server of 30 lines |
| The folder list | you | one line |
| The friction analysis | an agent with our skill | one page, a program of about 65 lines |

## What it cannot do

- Show how long agents waited, or what ph sees live.
- Count every failure of Codex.
- Promise that a finding is right about your work. The skill has only seen made-up sessions.

## Three sizes

| | What | Work |
|---|---|---|
| **Smallest** | AgentsView as it is with your folder list, and the skill | About 15 minutes |
| **Recommended** | The same with your look, one command to start it, and a check that the private folders stay out | About an hour |
| **Ambitious** | Also the pane search in ph, and waiting times and Codex failures on a page of our own | 2 to 4 hours |

Work is my own time as an agent, guessed from this round. All three install AgentsView on your Mac for real, which needs your yes, and a first read of your sessions by that program.
