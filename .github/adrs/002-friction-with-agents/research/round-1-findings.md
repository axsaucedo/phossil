# Findings of the first round

2026-12-25, run `2026-12-25-friction-agents`.

**No tool beats the plain agent.** One fresh Opus agent with a one-page instruction found all 16 of 16 points on all three sets, twice, with all 8 fixes each time. The best tool, agent-friction with its model step, found 16, 15 and 11. No tool that only counts got more than 6.

Each set is about 17 made-up sessions with 8 planted problems and 4 decoys. Finding a problem with its cause gives 2 points. A change that would remove it counts as a fix.

**What follows:** the hard part is no longer finding. It is what the agent may read, how much text a real week is, and whether a change helped.

## The tools

Points are for sets 3, 4 and 5. Tokens are for the model step on one set. Wrong statements are those that the files contradict, for each report; graders differ most on these. All rows are in [bench/scores.md](bench/scores.md).

| Who | Points of 16 | Wrong statements | Tokens | Reads | Worth taking |
|---|---|---|---|---|---|
| **Plain agent** | 16, 16, 16 | 0 to 1 | 127k to 214k | all three | The [one-page instruction](bench/baseline.md) |
| [agent-friction](https://github.com/nurettincoban/agent-friction) with a model | 16, 15, 11 | 0 to 6 | 76k to 88k | Claude Code | Code writes one evidence file, the model reads that and the repository. Half the tokens |
| [astern](https://pypi.org/project/astern/) with a model | 14, 14, 12 | 1 to 2 | 57k to 81k | Claude Code here | Good notes on each session, but it does not join them. 1 to 5 of 8 fixes |
| [totalrecall](https://github.com/modelflytao/totalrecall) | 14, 14, 12 | 2 to 8 | 110k to 155k | Claude Code, Codex | It remembers: a list of known problems, each with a count, a last date and a yes or no. It never opens the repository |
| [claude-reflect](https://github.com/BayramAnnakov/claude-reflect) | 10, 9, 6 | 0 to 1 | 105k to 133k | Claude Code | Turns what you say into rules. Blind to what you did not say |
| [mentor](https://github.com/smixs/mentor) | 4, 0, 1 | 3 to 4 | 55k | Claude Code, Codex | Its model sees only the first prompts and counts |
| agent-friction, rules only | 5, 6, 4 | 3 to 5 | none | Claude Code | |
| [AgentsView](https://pypi.org/project/agentsview/) | 4, 2, 5 | 2 to 3 | none | all three | The best viewer. Its friction page calls good edits errors, and it gave set 3, with eight planted problems, 93 of 100 and "Grade A" |
| Version 1 of ours | 4, 3, 4 | 1 to 3 | none | all three | Its reader of the three formats. It had 6 and 6 when it was built; today's graders are stricter |
| [cctx](https://pypi.org/project/cctx-cli/) | 1, 0, 1 | 2 to 3 | none | Claude Code | |
| [claude-doctor](https://www.npmjs.com/package/claude-doctor) | 0, 0, 0 | 0 to 2 | none | Claude Code | The same general rule on every set |

[Herdr](https://github.com/herdrdev/herdr) finds no friction. It is in spike 4.

**My guess at the reason:** the plain agent reads everything and also opens the repository. totalrecall never opens it, and often proposes a rule for a file that should be fixed. agent-friction opens it, but reads only what its rules picked. I did not test this by itself.

**Two runs agree.** The second run of each tool on set 3 was within one point of the first.

## The spikes

**1. Does something have to choose what the agent reads? No, but shortening helps.** Changed: the plain agent was already at the top, so counts could not make it better. I tested instead whether they save tokens, and what happens with three projects at once.

| On what | Points | Tokens |
|---|---|---|
| Set 5, raw files | 16 | 181k and 214k |
| Set 5, starting from version 1's counts | 16 | 195k |
| Sets 3 and 5, one at a time, shortened | 16, 16 | 153k and 144k |
| Three projects at once, raw files, 2.4 MB | 16, 15, 16 | about 490k. It ran out of room twice and went on from its own summary |
| Three projects at once, shortened to 0.4 MB | 16, 16, 16 | 312k |

Counts saved nothing in the one run I made. A program of about 50 lines, [trim.py](bench/trim.py), keeps what the person typed and cuts long output. It lost nothing on these sets, and saved about 10 to 30 percent of the tokens for one project and a third for three.

**2. Does the change help? In one trap of three, on a few runs.** Three small projects, each with a trap. In each, an agent fell in. Another agent read the logs, found all three causes and [changed one thing in each](spikes/2-changes.md). Then fresh agents did a different task, three times with the change and three times without.

| Trap | Falls without the change | With it |
|---|---|---|
| Nothing says that every change needs a line in the news | 2 of 3 | 0 of 3 |
| The tests need a table that is not in git | 0 of 3 | 0 of 3 |
| A check that takes three minutes | 0 of 3 | 0 of 3 |

Changed: the runs without the change were not planned. Without them I would have claimed three of three. An agent often avoids a trap by itself, so **one quiet session after a change proves nothing.** The change that helped is the rule that only the person knew.

**3. What does a pass cost?** I read the sizes of your last two weeks and version 1's counts, no text.

A middle project in one week is about the size of sets 3 and 5, and those took about 150k tokens. A busy project would take many times that, in several passes.

**These leave out the helper sessions** that your agents start. Those hold more calls than the main ones, so reading them too would cost several times as much in all. The estimate is about 390 tokens for each call, from the run with three projects at once. It is measured on made-up sessions, so it can be off by a factor of two or more.

Many project-weeks are small. An hourly pass would cost at least 40k tokens for each busy hour, and one hour cannot show that something happens again. **So: one project, one week.**

**4. What does ph see? Something about all five, without a change to ph.** I ran my own ph with five fake agents. They tell ph their state themselves, as Claude Code does. No real agent was tried.

| The agent | What ph has on it |
|---|---|
| waits for you | the question, and since when |
| hangs | working, with no change since. Nobody can tell that from honest long work by this alone |
| ended, you did not see it | done, and nobody looked |
| quit with an error | exit 1 |
| never read your message | sent, and no work after it |

Session files cannot say that you did not look, or that a message never arrived. In Herdr I had to report the states myself, so that is a weaker test. Its list showed the states but no times and no message.

## Where it broke

- All nine tools installed in 2 to 17 seconds each.
- astern's last step, the proposals, needs `gh`. I did not give it that, so nobody saw that step.
- totalrecall loses its own instruction file when installed the normal way, without a word. I copied it back. Its headings are in Chinese.
- claude-reflect's scripts for corrections found almost nothing. What it found came from the model reading the sessions.
- The first plain run on set 3 looked at a git log and saw the history of this repository. I checked: nothing about the answers is in it. I told the later runs not to use git.
- Two of totalrecall's 23 answers on set 3 used words from an earlier prompt, which the real tool would not allow.

## Who did what

**I ran:** the installs, the refusal test of the sandbox, every program, spikes 3 and 4, and the count of falls in spike 2. **Workers reported:** all model steps, the changes in spike 2, set 5 and its key, and all grades. **Nobody ran:** the tools with their own model. The sandbox refused them the real `claude`, so an Opus worker answered with the tool's own prompt. It is the tool's method, not exactly the tool. Nobody ran `/insights` either; the author of agent-friction published 11 to 13 of 16 for it on sets 3 and 4. Nobody ran a pass on real sessions, or started one with `ph auto`.

**Time and tokens:** just over an hour of trials and 6.7 million tokens in 53 workers, without my own. I had said 4.5 to 5 hours and 5 million.

## What this does not show

- **The top of the scale is too low.** Every version of the plain agent has 15 or 16. The sets cannot tell which is better, and real weeks are harder: longer, messier, with fewer problems for each page.
- **Models wrote the sets, read them and graded them.** All of it is the same family.
- Sets 3 and 4 come from the author of agent-friction. On set 5, which is ours, that tool lost 5 points. Only one of them is because it reads Claude Code only.
- Spike 2 has three runs on each side, one trap that says something, and one agent for all three tasks of a run.

**Another round?** Not with made-up sessions. The next open question is whether the findings are right about your work, and only you can say that, after you decide what an agent may read.
