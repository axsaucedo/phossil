# Proposed research: a friction miner that reads

Proposed on 2026-12-25. Nothing below starts until you approve it.

## The question

**Can an agent, pointed by fixed counts at the right places, tell you why your agents lose time and which one change would help, often enough and cheaply enough to run inside ph?**

Version 1 counts right and explains badly. On two answer keys it had never seen, it found 6 of 16 points. A published tool that lets a model read found 13 to 16 on the same keys. It also proposes nothing.

## What we know already

- **An agent can't read everything.** Two weeks of your sessions are about 3.2 GB. A whole answer key is about 1 MB. So something must choose what the agent reads. My guess is that this is the real job of version 1's code: to point, not to judge. The first spike tests it.
- **Others do parts of this.** AgentsView reads more than 50 agents, shows usage and search, and scores the health of a session. Claude Code's `/insights` lets a model read recent sessions and advises. agent-friction and astern use rules first and a model after. In the first round we read their documents but ran none of them.
- **ph has most of the parts.**
  - `ph auto` runs an agent every hour, and `--skip-if` keeps it from waking when nothing happened. Its features page says that this was tested with fakes only.
  - `ph ls` says who is blocked and on what.
  - ph's log holds each change of state with its time, and never the text you type or what a pane shows. So the time an agent waited for you may already be in there.
- **You have made such findings by hand.** The eleven `PH-FEEDBACK.md` files of run 3 hold about 90 notes. Nobody collects them. They show what a useful finding looks like.
- **Cheap findings can do harm.** At tldraw, issues written by a model described bugs that did not exist, and other agents then fixed them. So what a finding must prove before it becomes work is part of the question.

## Desk research

Two workers, with links and dates for each claim.

1. **Tools that read sessions.** AgentsView and the other tools of Kenn Software, ccusage and its like, `/insights`, session viewers, tools that turn sessions into instructions or skills, and tracing for agents. For each: what it reads, what code counts and what a model reads, where it shows it, how a finding becomes a change, what it does with private text, and what its users miss. The answer I look for: **is there something you should simply use instead?**
2. **ph and the loop.** What ph sees that session files don't, where the miner could live in it (a view, a line in the sidebar, an automation, a report, a plugin), and how a finding travels from there to a fix and back to a check that it helped. From your ph and factory research, read only.

## Spikes

All on made-up sessions. The readers are fresh Opus subagents, two at once at most.

| | Question | How | The idea fails if |
|---|---|---|---|
| 1 | Does an agent find more than the rules, and how much does it invent? Do the counts help it? | Keys 3 and 4. On each, two agents get only the sessions and the repository, and two also get version 1's output. No reader sees a key. Someone else grades, without knowing which is which. | It finds fewer than 11 of 16, the lowest score of `/insights` on these keys, or invents more than 2 findings a set |
| 2 | Do two runs agree? | The same eight reports, compared in pairs. | Half of the findings appear in one run only |
| 3 | Does the change it proposes help? | Three small made-up projects, each with a trap that notes every time an agent steps in it. A fresh agent works there and falls in, the reader proposes one change, we make it, and another fresh agent does the same task. | The trap still catches agents in two of three |
| 4 | What does a pass cost? | Tokens and minutes from spike 1. Then version 1 counts, on your real sessions, how much text it would point to in two weeks and in one hour. Only sizes, no text. | An hourly pass costs more than the friction it could save |
| 5 | What can a program in a pane learn from ph today? | A ph daemon of our own with fake agents: one waits for you, one hangs in a command, one ends unseen, one quits, one gets a message it never reads. | Fewer than three of the five can be seen without a change to ph |

Spike 2 matters most to me after spike 1. If two runs name different problems, a weekly comparison means nothing.

**What the spikes can't show.** Models wrote the answer keys, so an agent may find them easier than your real sessions. Keys 3 and 4 have been graded before, but only against the rules. Whether findings about your own work are true, only you can say, and only once you allow the reading.

## Your private text

Not decided here. Until you decide, no agent opens your sessions. The proposed ADRs will lay out which folders may be read, how your private folders stay out, and what a report may quote.

One thing to know now: "on this Mac" can't mean that the text stays on this Mac. An agent on your Claude plan sends what it reads to Anthropic, as your normal sessions do. Only a local model would avoid that, and the brief rules out other models for these spikes.

## What you get

A findings note with every number, also the bad ones. Then I propose the decisions, with a page on what it could be in ph, and stop again.

The six spikes of the first round took 27 minutes. These start more agents, so I expect one to two hours.

## What I need from you

Approve this, or change it. Two choices you may want to turn around:

- I treat **"use AgentsView or `/insights` and build nothing"** as a possible result.
- I test the reading **before** anything in ph, since a view in ph is worth little if the findings are wrong.
