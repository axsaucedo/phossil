# What it could be, round 3

One page, 2026-12-25. The decisions are in [adrs/proposed-adrs-round-3.md](adrs/proposed-adrs-round-3.md).

## In five sentences

You open a pane in ph and see your sessions of Claude Code, Codex and Copilot, in ph's neon. You type, and what was said, run or printed anywhere comes up while you type. You open a session and read it folded: your words, the agent's, and its calls in one line until you want more. A second screen shows when you work, on what, what fails and what waits. Sessions that are live say so, and one key takes you to their pane.

## What you see and do

1. **You open it.** Whoever waits for you is on top, with the question. The rest follow by time.
2. **You move down the list.** Beside it are the facts of each session: calls, failures, waiting, tokens, helpers, and the last words.
3. **You type.** The list becomes the sessions that match, and the passage lights up beside it.
4. **You press enter** and stand at that passage in the session. `n` goes to your next message, `f` to the next failure, and enter opens a call to show all it printed.
5. **You press ctrl-o** and are in the pane of that session. If it is not live, it goes on in a new tab.
6. **You press tab** for the insights: calls a day by agent, when you work, projects, what fails most, waiting, tokens by model.
7. **When something keeps going wrong,** you ask an agent to run the friction skill on that project.

All of it runs today on made-up sessions, but for one thing: going on with a past session is written and not tried.

```sh
.github/adrs/002-friction-with-agents/research/spikes/terminal/sessions.sh
```

## What is whose

| Part | Who | Size |
|---|---|---|
| Reading the sessions, folders, failures, tokens | your extension `agent_data` | about 900 new lines on a branch, tests and their sessions included |
| The index and the insights | DuckDB and SQL | about 85 lines |
| The viewer | Python | about 400 lines |
| Who is live, going to a pane | ph, as it is | nothing new |
| Why things go wrong | an agent with the friction skill | one page and a small program |

## What it cannot do

- Find a word in the middle of a very long output.
- Say why something failed. That is the skill.
- Promise that it feels right with all of your history. It has only shown made-up sessions.

## Three sizes

| | What | Work |
|---|---|---|
| **Smallest** | The spike with your folder list, on your sessions, and a check that no other folder is in the index. You use it for some days | 1 hour |
| **Recommended** | The same made solid: checks that drive the real program, one viewer at a time, who typed what told right, all of your history measured, a command to open it, and the skill in your harnesses | 3 to 5 hours |
| **Ambitious** | As a ph plugin that others can install, a time line on engine-2d, and in Rust if Python is in the way | Unknown. It waits for the plugins and the engine |

Work is my own time as an agent, guessed from this round, where the spike and the changes to the extension took about 35 minutes. I would start with the smallest, because only your own sessions can show whether you use it.
