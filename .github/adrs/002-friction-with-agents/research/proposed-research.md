# Proposed research: run the tools that exist, then decide what to build

Proposed on 2026-12-25, second version. The first one mostly planned to read about tools. This one runs them. **I downloaded and ran nothing yet, and start nothing before you approve.**

**The question:** which existing tool, if any, finds what goes wrong in agent sessions and what to change? Does any of them beat one fresh agent with a one-page instruction? And what can only ph see?

## In short

| Step | What | Time |
|---|---|---|
| 1 | Install 9 tools under one folder and run them, with ccusage, on the same made-up sessions | 1.5 hours |
| 2 | Run the plain agent on the same sessions, then grade everything blind | 1.5 hours |
| 3 | Four spikes, shaped by what the trials show, one of them on ph | 1 to 1.5 hours |
| 4 | Findings note, then I stop at the proposed decisions | 0.5 hour |

**4.5 to 5 hours, and roughly 5 million tokens of your plan.** Both are estimates. Workers here took 3 to 5 minutes and about 100,000 tokens each today, and this needs about 40 of them, two at once.

## What the search found today

22 GitHub searches and 10 web searches gave about 210 repositories. Two things are new since the first round:

- **AgentsView now has a Friction Log**: a daily page of failing tools, corrections and interruptions, by rules, each with a link to the message.
- **agent-friction has a step where a model finds the cause in the repository.** Its author reports 13 to 16 of 16 points with it, and 5 and 6 without. Version 1 of ours has 6 and 6.

### To run

Stars and versions are from GitHub, PyPI and npm today. The rest is from their documents, and the trial checks it.

| | Tool | Stars | Who judges | Why it is in |
|---|---|---|---|---|
| 1 | AgentsView | 6,789 | rules, a model if asked | You named it. Friction Log and health scores |
| 2 | agent-friction | 1 | rules, then a model | The best published score |
| 3 | astern | 0 | rules, then a model | The model judges only what the rules pick, which is close to my own guess |
| 4 | mentor | 89 | a model | Little code, a report like `/insights` |
| 5 | cctx | 9 | rules | Writes changes to CLAUDE.md and measures them later |
| 6 | claude-reflect | 2,049 | rules, then a model | The most used one that turns corrections into rules |
| 7 | totalrecall | 2 | a model | Reads Codex too, and proposes, applies and checks a rule |
| 8 | claude-doctor | 622 | rules | Known, small, writes rules |
| 9 | Herdr | 56,441 | none | The multiplexer closest to ph. For the ph part only |
| 10 | ccusage | - | none | Already installed. The reference for tokens |

### Cut

| Tool | Why not |
|---|---|
| Claude Code `/insights` | It reads your real session folder, and another folder needs a login of its own. Its published scores on two of our sets stand in: 11 to 13 of 16 |
| Copilot `/chronicle` | Needs your account |
| Latitude, Ratel, Langfuse | They find failures in traces or show them, but need servers, and our sessions would have to be converted first |
| Phoenix, MLflow | Tracing for apps you write. Same conversion |
| CodeBurn, tokscale, Claude-Code-Usage-Monitor | Cost only, which ccusage covers. CodeBurn sends telemetry unless you turn it off |
| claude-devtools, Claude Code History Viewer, Agent Sessions, claude-view | Viewers. You would do the finding |
| coding_agent_session_search | Search only |
| contextrot | One question: do agents get worse as the context fills? |
| ferret | No licence. Ranks waste by rules, as version 1 does |
| agent-retro | One session at a time |
| claude-adam, rematch | Install hooks into your real settings, or need another agent program |
| agent-deck, tmux-overmind | Dashboards over tmux. Herdr covers them |

## The bench

| Set | Sessions | Planted | Note |
|---|---|---|---|
| 3 and 4 of version 1 | 18 and 17 files, Claude Code | 8 problems and 4 decoys each, 16 points | Written by the author of agent-friction, so that tool may have an advantage |
| 5, new | about 15, all three agents | 8 problems and 4 decoys | Written before the trials by a worker who does not know the tools. It includes waiting, which the others lack |

**Written down for each tool:** set-up time, which agents it reads, what code counts and what a model reads, what it shows and where, minutes and tokens, where it broke, points found, things invented, and whether a finding becomes a change. The real output is kept, with pictures of the screens.

**The baseline:** one fresh Opus agent, one page of instruction, the session files and the repository. Twice on each set. **If no tool beats it, the note says so in its first line.**

**Grading:** a worker who knows neither the tool nor who wrote the report. Tools with a model run on each set once, and twice on one set, to see how much two runs agree.

## Then the spikes

| | Question | Stops the idea if |
|---|---|---|
| 1 | Is the best reader better when version 1's counts tell it where to look? Two weeks of your sessions are too much to read whole, so something has to choose | The counts make it miss more |
| 2 | Does the proposed change help? A small made-up project has a trap that counts each fall. An agent falls in, we make the change, a fresh agent tries again. Three projects | The trap still works in two of three |
| 3 | What would a pass cost on two weeks, and on one hour? Version 1 measures the size of the text on your real sessions. Sizes only | An hour costs more than it could save |
| 4 | What does ph see live that no tool can? A ph and a Herdr of our own, with fake agents: one waits for you, one hangs, one ends unseen, one quits, one never reads a message | Under three of five are visible without a change to ph |

I may change these after the trials. The note will say what I changed and why.

## To approve: the downloads

Everything goes under `tmp/trials`, caches too. Nothing is installed on the system, and nothing is added to your Claude Code, Codex or Copilot. One command removes it all. The packages also bring their own dependencies from PyPI or npm.

| Tool | Source | Version | How |
|---|---|---|---|
| AgentsView | PyPI `agentsview` | 0.53.0, 66 MB | `uv`, own environment |
| agent-friction | `github.com/nurettincoban/agent-friction` | commit `5355de09593c` | `git clone`, `uv` |
| astern | PyPI `astern` | 0.0.93 | `uv`, own environment |
| mentor | `github.com/smixs/mentor` | commit `bc5135617900` | `git clone` |
| cctx | PyPI `cctx-cli` | 1.24.4 | `uv`, own environment |
| claude-reflect | `github.com/BayramAnnakov/claude-reflect` | v3.3.1 | `git clone` |
| totalrecall | `github.com/modelflytao/totalrecall` | commit `8494be321296` | `git clone`, `uv` |
| claude-doctor | npm `claude-doctor` | 0.0.3 | `npm`, no install scripts |
| Herdr | `github.com/herdrdev/herdr` releases, `herdr-macos-aarch64` | v0.9.5 | one binary, no installer |

**What keeps your sessions out:**

- Each tool gets a made-up home folder. astern, for example, reads every Claude folder it can find.
- Each runs in a macOS sandbox that refuses to read your real `.claude`, `.codex` and `.copilot` folders, to write outside the trials folder, and to use the network. I test that refusal before the first tool runs.
- Tools that want a model would start your `claude` program. They don't get it. A fresh subagent does that step with the tool's own prompt. So it is the tool's method, not exactly the tool, and the note says so.
- That subagent and the baseline do send text to Anthropic, as all my work does. It is made-up text only.

## What this can't show

The sessions are written by models, not by people. A tool that does well here may still be wrong about your work. Only you can judge that, after you decide what an agent may read. That choice comes with the proposed decisions, not here.

## What I need from you

1. The nine downloads: all, or without some?
2. The time and tokens. For about half: run five tools (1, 2, 3, 6 and 9) and leave out set 5.
