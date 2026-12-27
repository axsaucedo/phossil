# What it could be

> **Superseded on 2026-12-25, never approved.** The owner chose a session viewer instead, with the friction analysis as a simple skill. See [the second round](research/proposed-research-round-2.md).

One page, 2026-12-25. The decisions behind it are in [adrs/proposed-adrs.md](adrs/proposed-adrs.md).

## In five sentences

Once a week an agent reads what happened in one of your projects. It finds what kept costing time, looks in the repository for the cause, and proposes one exact change for each. You read a page in ph and say yes or no beside each finding. An agent makes the changes you said yes to, on a branch. The next pass tells you whether the trouble came back.

## What you see and do in ph

1. **Saturday morning.** `ph auto` starts the pass in a pane of its own. Your focus doesn't move. In a quiet week it doesn't start.
2. **A few minutes later** the report is ready, and the agent waits in its pane.
3. **You go to that pane and say "show me".** You get one page: a small table of facts on top (sessions, calls, tokens and waiting for each agent), then ten findings at most.
4. **You write beside each finding:** yes, no, or what it got wrong. Your notes go back to the agent that is waiting. That is `ph view --wait`, which exists today.
5. **The changes** appear as a branch with one commit each. You merge, or not.

Steps 1 to 4 use commands that ph has now, plus a small check for a quiet week that has to be written. I read that in its help. Nobody has run them together for this yet.

## One example, from real output

From spike 2, on a made-up project called ledgerbox. An agent added a line with the total to a list. Then the person typed:

> good. but i had to write the line in the news myself again. members read that page, whatever changes for them has to be on it

Another agent read the log of that work and the repository, and wrote:

> **Finding.** The agent did not add the new total line to the news for members. The person wrote it.
>
> **Cause.** Nothing in the repository says who reads `docs/news/` or when to add to it.
>
> **Change.** In `CLAUDE.md`: "Members read `docs/news/`. When a change alters what they see or can do, add a line for it to the file of the current month (`docs/news/YYYY-MM.md`, create it if missing) in the same commit."

**Did it help?** Fresh agents got a new task there. Without the change, two of three forgot the news. With it, none of three did. That is a small number, and it could be luck.

A whole report, on 15 made-up sessions of three agents, is here. It found all eight planted problems. The agent read two other projects in the same run:

```sh
ph view tmp/trials/out/reports/set5-mixtrim-1.md
```

## What is an agent, and what is code

| | Who | Why |
|---|---|---|
| Find, explain, propose | agent | 16 of 16 points on made-up sessions with 8 planted problems. Rules got 6 at best |
| Make a change you approved | agent | It is ordinary work on a branch |
| Shorten the sessions | code | Lost no point, and saved 10 to 30 percent of the tokens for one project |
| Count | code | A count must be right each time. Version 1's calls and tokens equal ccusage and jq. Its waiting count misses some Codex waits |
| Decide which projects are read | code, from your list | It must not depend on an agent behaving |
| Yes or no | you | |

## What a pass costs

About 150,000 tokens and 2 to 3 minutes for a project of the size of the made-up ones and one week. A busy project would take many times that. That leaves out the helper sessions that your agents start; with them it is several times as much. I got this from the number of calls in your sessions and the rate on made-up ones, so it can be off by a factor of two or more.

## What it cannot do

- **Promise that it is right about your work.** The trials were made-up sessions, and easier than a real week.
- Say that a change fixed something. It can only say that the trouble did not come back, and how often it had the chance.
- See what never reached a session file: that you were away, or that you gave up and did it by hand.
- See what the helpers of your agents did, at first. It sees what they were asked and what they answered.
- Tell an agent that hangs from one that works for long.

## Three sizes

| | What | Work |
|---|---|---|
| **Smallest** | One command that shortens one project's week, and the one-page instruction. You start it and read the page | Under an hour |
| **Recommended** | The smallest, plus the weekly start in ph, your yes or no, the branch, and the list that remembers | 2 to 4 hours |
| **Ambitious** | The recommended one, plus ph's own log (agents that waited, quit, or never read a message), several projects at once, and findings that go as work into your software factories | Unknown. It needs changes in ph |

Work is my own time as an agent, guessed from today, when the nine tools and four spikes took just over an hour. I would build the smallest first, run it on one project you name, and let you judge its first real report before anything else is built. If that report is not useful to you, the rest is not worth building.
