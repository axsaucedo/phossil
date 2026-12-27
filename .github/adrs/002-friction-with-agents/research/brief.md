# Brief: the friction miner again, with agents, and inside ph

From the overseeing session, on the owner's word of 2026-12-25. He is at the keyboard. This follows the `workflow-automations:repo-new-adr-rpi` skill exactly: **every proposed-*.md waits for his approval before its work starts.**

## What he said

After the walkthrough of version 1:

- "Fixed code is pretty useless, honestly."
- "Rerun a /workflow-automations:repo-new-adr-rpi as it really doesn't make sense for this to be done purely programmatic. Still relevant to get insights such as static stats like how often, and what breakdown of harness and etc, but not fully. Research also other projects like agentsview and etc. Also based on the context so far. I think we can now actually integrate it further with ph. Kick that off."
- On the same day, about the intent tool: "If this was less programmatic and more actual undeterministic with agent loop I could see more value."
- Earlier, about ph (phactory): he wants it to be the IDE for his software factories. Using it should produce rich logs of errors and insights; an automated loop, for example once an hour if there was enough activity, should start an agent that reviews them and writes reports or issues; and fixes should happen inside the loop that reconciles intent.

## What to do

A new design record in `.github/adrs/002-friction-with-agents/`. Run id for every commit of this work: `2026-12-25-friction-agents`.

1. Write `research/proposed-research.md`: the question, what exists already, the desk research and the spikes you would run. Short, for him to read. Commit it, tell him in this pane with its absolute path, and **stop** until he approves or changes it.
2. Then the research, with a findings note for the round.
3. Then `adrs/proposed-adrs.md`: as few ADRs as the decisions need, three at most, each decision with one-line options and your recommendation. With it, one page `WHAT-IT-COULD-BE.md` for him: what it is in five sentences, what he would see and do in ph, one worked example from real output, what is an agent and what is fixed code and why, what a pass costs, what it cannot do, and two or three shapes (smallest useful, recommended, ambitious). **Stop** again.
4. Then `plan/proposed-plan.md`, and **stop** again. No build before he has approved the plan.

No worker approves a proposal in his place. A worker may review one before he sees it.

## The problem to research

Version 1 counts well and diagnoses badly: its counts equal ccusage and jq, and its grouping by fixed rules finds 6 of 16 planted problems where tools that let a model read find 11 to 16. It says what and not why, and proposes nothing.

What he wants is closer to this:

- **Fixed code for what is a fact.** How often, how long, how many tokens, split by harness (Claude Code, Codex, Copilot), by project, by tool, by day. Version 1's readers and counts are a candidate to keep; say what to keep and what to drop.
- **An agent for what needs reading.** Why a group of failures happens, whether a correction by him was a real correction and what the agent should have known, what one change (an instruction, a Makefile target, a permission, a skill, a fix in ph) would remove the most friction, and whether last week's change worked.
- **Inside ph.** ph already sees every pane, every agent's state, what waits for him and for how long, and keeps a log of commands. Research what friction ph can see live that session files cannot (time blocked on a prompt, a hung command, a pane nobody looks at, restarts, messages that were never read), and what the miner should be there: a view in a pane, a line in the sidebar, something an automation runs on a schedule (`ph auto`), a report he opens, issues it files, or a plugin. Plugin research for ph is at ../software-factories/.github/adrs/001-software-factories/research/phactory/plugins/README.md and ../software-factories/.github/adrs/001-software-factories/research/phactory/plugins/ph-seams.md. ph's repository is at ../agentic-multiplexer, read-only: read `adrs/features.md`, `docs/protocol.md`, `src/skill.md` and how `ph auto` works.
- **The loop.** What comes out has to become work: who gets the finding, how it is checked that the fix helped, and how this is a "source" for a software factory. His definition and the research are in ../software-factories/.github/adrs/001-software-factories/research/concepts/software-factory.md, ../software-factories/.github/adrs/001-software-factories/research/sources/ and ../software-factories/.github/adrs/001-software-factories/research/runs/run-3-lessons.md. The PH-FEEDBACK.md files of the eleven run 3 repositories under ~/Programming/agentic are a hand-made example of exactly this kind of finding.

## Desk research

Others who mine agent sessions or show what agents do. He names AgentsView (Kenn Software); the wiki has pages on it and on related tools under ../software-factories/.github/adrs/001-software-factories/research/entities/ (kenn-quixote.md, kenn-software.md, kenn-tspp.md, peter-steinberger.md, flow-limits.md, inbound-issues.md). Check what is current, since these change fast: AgentsView and the other Kenn Software tools, ccusage and similar usage tools, Claude Code's own insights and usage commands, session viewers and log browsers for Claude Code, Codex and Copilot, tools that turn sessions into instruction or skill changes, and observability for agents (traces, evals from production sessions). For each: what it reads, what is counted by code and what a model reads, what it shows and where, how a finding becomes a change, how it treats private text, and what people say is missing. Sources with links. If a page will not load with a plain fetch, use a real browser, read-only, and do not report it as unchecked.

## Private text: his decision, not yours

Version 1 left open whether a model may read the text of his messages. An agent loop needs to. This is for him to decide in the proposed ADRs, with the options laid out: which projects and folders an agent may read (some of his sessions are from private folders and must stay out), that reading happens on this Mac in a session of his own plan and nowhere else, what a report may quote, and that nothing from a session ever goes into this repository, a commit, a picture or a log. Until he has decided:

- **Spikes use made-up sessions only,** as the walkthrough did, or the answer keys that version 1 used.
- No worker opens his real session files. Counting them with version 1's fixed code is allowed, as before, and its output is not pasted anywhere.
- No real project, tool, person or file name from his sessions in any file, commit or message.

## Spikes to propose

Each tests one question with the smallest thing that can. For example:

- On the answer keys with planted problems, does an agent that reads the sessions find more than the 6 of 16 of the rules, and how many does it invent? Twice with fresh agents: how much do two runs agree?
- Does giving the agent version 1's counts first make it better or only cheaper?
- What does one pass over two weeks cost in time and tokens, and what would an hourly pass over only the new activity cost?
- From made-up sessions with a known cause, does the agent propose the change that removes it?
- What can a program in a ph pane learn from ph today about waiting and blocked agents, without anything new in ph?

Workers are subagents on the Opus model, two at once at most, each with a brief that carries the run id and the rules. The agent in a spike is such a subagent. No API keys and no other model.

## Rules

- All rules of `.github/copilot-instructions.md` hold: worktree and merge, very small commits with a conventional subject and a body that says why and how it was verified, the run trailer, no listing of variables, no `cd` in shared commands, temp files in `./tmp`, stop what you start.
- Other repositories are read-only. Never touch his running ph or `~/.ph`; a ph daemon of your own for a spike is fine.
- Absolute paths in everything you write for him to run.
- Say what you ran, what a worker reported and what nobody ran, separately. A spike that shows the idea does not work is a result.
- Version 1's code is not to be built on blindly and not to be deleted in this round. The plan says what stays.
