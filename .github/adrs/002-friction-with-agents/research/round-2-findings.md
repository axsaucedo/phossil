# Findings of the second round

2026-12-25, run `2026-12-25-friction-agents`, 18:00 to 18:20 UTC, about 480,000 tokens in three workers.

**Use AgentsView. Don't build a viewer.** It is fast at your size, reads all three agents, can keep your private folders out, and takes your purple neon from 15 lines of style. **The friction analysis works as one skill file:** 16 of 16 points and all 8 fixes on both sets I tried, graded blind.

## Look at it

On made-up sessions, as large as two of your weeks:

```sh
.github/adrs/002-friction-with-agents/research/spikes/viewer/view.sh
```

It opens the browser. Ctrl-C ends it. While it runs, the same search in a ph pane beside it:

```sh
~/.pyenv/versions/3.13.6/bin/python3 .github/adrs/002-friction-with-agents/research/spikes/viewer/pane.py
```

## The six questions

| | Question | Answer |
|---|---|---|
| 1 | Good enough at your size? | **Yes.** 5.5 GB is read in 3 minutes once, then in a second. Search answers in 0.3 s or less from three letters on. The largest session, 3,805 calls, opens in 1.1 s |
| 2 | Can it keep your private sessions out? | **Yes.** One line lists the folders it may read. Nothing else was in its database |
| 3 | Can it have your look? | **Yes,** by a small server that adds a stylesheet to its page. No copy of its code |
| 4 | What would our own be like? | **Not built.** I dropped this after 1 to 3. A second viewer could only have been prettier, and the look was already solved |
| 5 | Where do you look at it? | **The browser.** The pane search works too, but shows one passage and not a session. `ph find` already covers titles and what you typed |
| 6 | Is the skill simple? | **Yes.** One page and a program of about 65 lines, for one project you name |

Details of 1 to 3 are in [the spike note](spikes/1-agentsview-at-size.md). The skill is in [spikes/skill/friction](spikes/skill/friction/SKILL.md).

## Where AgentsView falls short

- **Failures of Codex:** it saw 7 of 13 on set 5. Calls and tokens were exact for all three agents, and failures were exact for Claude Code and Copilot in the large archive.
- **Waiting:** it does not show how long agents waited, or for whom.
- **Its "Quality" and "Friction Log" pages** mislead. In round 1 they gave eight planted problems a "Grade A". Use the skill for that.
- **One or two letters** searched in all tool output took 12 s once. Its search window looks only in what was said, so this hits the pane and the command line.
- **It copies the text of your sessions** into its own database, about half their size.
- **It moves fast:** 91 releases since February. The look depends on its colour names, so an update can turn some colours back to its own.
- **Its "Generate" button** lets a model read your sessions. It does nothing unless you press it.

## The skill

| Run | Points | Fixes | Wrong statements | Tokens | Time |
|---|---|---|---|---|---|
| kilnlog, set 4 | 16 | 8 | 1 | 120k | 1.7 min |
| mossgate, set 5, three agents | 16 | 8 | 0 | 156k | 3 min |

Both ran on a home folder with three projects mixed. The program left the other two out. One of the agents noticed that messages typed while an agent works were missing from the text. That was a bug, also in round 1. It is fixed, and **the fixed version has not been graded again**.

It needs nothing from the viewer. It is written in the form that Claude Code, Codex and Copilot all read. **Only a Claude agent ran it.**

## Who did what

**I ran:** everything about AgentsView, the pane, and the two servers, in the sandbox. **Workers reported:** the two runs of the skill and the grades. **Nobody ran:** AgentsView on your real sessions, the skill in Codex or Copilot, the pane search inside ph, or any other viewer. Three wait for your yes in [the proposal](proposed-research-round-2.md). Since AgentsView is enough, I would leave them.

## What this does not show

- **Whether you like it.** Only you can say that; the command above is for it.
- Real sessions have pictures, odd records and longer histories than two weeks. The first read will take longer.
- The sets for the skill are the same easy ones as in round 1.
