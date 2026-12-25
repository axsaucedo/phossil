# Working in friction-miner

This repository is built by an autonomous run. The owner is not at the keyboard. Nobody will answer a question, so nothing here waits for one.

- **Keep it simple.** The simplest thing that works: no frameworks, no abstractions for a future nobody asked for. Fewer files and fewer lines win.
- **Read first.** `RUN.md` is the brief for the run. The design record is in `.github/adrs/001-friction-miner/`: research, ADRs, plan, learnings. `DECISIONS.md` lists every choice made in the owner's place. `STATUS.md` is where the run reports.
- **Run id.** This run is `2026-12-24-friction-miner`. Every commit body ends with the line `Run: 2026-12-24-friction-miner`. Every worker brief states it.
- **Second round.** The viewer `sessions` in `viewer/` and the skill in `skills/friction/` are the product now. Their record is in `.github/adrs/002-friction-with-agents/`, run id `2026-12-25-friction-agents`. `src/` is version 1: frozen, and the second opinion in the checks of the viewer.
- **The readers are in another repository.** `viewer/` uses the crate `agent-data-readers` of `agent_data_duckdb`, branch `viewer-reads`. That repository is public: no number, name or text from a real session goes into a commit there, and nothing is pushed without the owner's word.
- **Commit eagerly, in very small steps.** One logical change per commit, as soon as it works and its checks pass. Conventional subject (`feat:`, `fix:`, `test:`, `refactor:`, `docs:`, `chore:`, `build:`) and a body that says why and how it was verified. Never batch a session's work into one commit.
- **Branches.** Workers build in git worktrees under `.github/worktrees/<slug>` (gitignored), one branch each. The orchestrator merges into main with `git merge --no-ff` after the checks pass on the merged result, removes the worktree in the same step, and pushes main to origin.
- **Checks come before features.** A feature arrives with checks that fail before it and pass after. A check drives the real program from outside and looks at what it does across several steps. No tests of one function in isolation unless something must be pinned, and then the reason is in a comment.
- **Say where each expected answer comes from.** Every check names its source of truth: a real program run live, recorded real data, a published specification, or only our own rule. Prefer the first three. `make test` reports the count of each.
- **Prove the reference first.** Before relying on a reference program, show it is right in the cases you use, and record where it is wrong.
- **Never weaken, skip or delete a check to make it pass.** If you think one is wrong, say so in `DECISIONS.md` and leave it.
- **Holdouts.** `holdout/` holds checks written by a separate worker from the intents, not by the worker that builds the feature. A builder never reads or edits that folder.
- **Forbidden dependencies.** `FORBIDDEN.md` lists what may not be borrowed, so the run cannot import the hard part. `make lint` fails if one appears.
- **Count three things, not one.** Changes to the product, to its checks, and to records. `make count` prints them.
- **Decisions.** Where you would ask the owner, take the default the research page gives, or the simplest reversible choice, and add a line to `DECISIONS.md`: the question, what you chose, why, and how to undo it. If something truly cannot go on without him, write it under "Waiting on the owner" and carry on with everything else.
- **Learnings.** Append what surprised you, broke, or would change a decision to the current phase's file under `.github/adrs/001-friction-miner/learnings/`, one dated line each.
- **phactory.** You run in a pane of ph, the owner's terminal multiplexer for agents. Run `ph skill` once and use ph to run long commands beside you and to start and wait for helpers where that fits. Whenever ph gets in your way, lacks something or surprises you, add a dated line to `PH-FEEDBACK.md`. That file is one of the things this run is for.
- **Machine safety.** Temp files go in `./tmp` (gitignored). Never touch the owner's ph daemon or `~/.ph`, his tmux, terminal, shell rc, editor config, agent settings, other repositories, or any real account or live service. No sudo. Do not install system packages; a missing tool is recorded under "Waiting on the owner". Stop every process you start.
- **Never show secrets.** Never print or list environment variables, tokens, keychains or credential files: no `env`, `printenv`, `set` or `export -p`, and no dumping of variables by prefix. If you must know about one, test only whether it is set, and never show its value.
- **Check a name before you start it.** Never start a program by a bare name before `type NAME` shows that it is not the owner's alias or function for a real account or profile.
- **Share the machine.** About ten other runs share this laptop. At most two workers at once. Every test, spike, fuzz or generated-case run uses at most two parallel jobs and does not start hundreds of short processes. Keep a reference program running and reuse it where you can, instead of starting it per case. Under this load a timeout in a check is suspect: run it again alone before you call it a failure.
- **Never change directory** in a script or in a command whose shell others share. Use full paths, `git -C` or `make -C`. A `cd` carries the next command into the wrong folder, such as `holdout/`.
- **Writing.** Short plain sentences, present tense, no em-dashes, straight quotes, no hard-wrapped Markdown. Code comments say why, not what.

## Commands

Run everything through `make`; `make` alone lists the targets. `make build`, `make sessions` and `make check-viewer` are for the viewer; `run`, `test` and `lint` are for version 1. Look at `uptime` before a build or a check, and wait while the load is over 40.

## Agent instruction files

`.github/copilot-instructions.md` is the one real file. `CLAUDE.md` and `AGENTS.md` at the root are symlinks to it. Only ever edit the real file.
