# Proposed plan

Four phases. Each has one builder in one worktree, and ends in something that works. The checks of a phase are committed before the feature and are seen to fail first. The holdout worker writes `holdout/` beside phases 1 and 2 and never sees the code.

| Phase | What works at the end | How it is verified |
|---|---|---|
| 1. Claude Code counts | `sessions`, `calls`, `refusals`, `tokens` for Claude Code; `make setup`, `run`, `test`, `lint`, `count` | ccusage on the same made-up files; `jq` for raw flags; the sandbox run with its control; marker search |
| 2. Copilot and Codex counts | the same four commands for all three agents | ccusage for Codex, and for Copilot closings alone; `jq` for `success`, exit codes and command status; copied records counted once |
| 3. Friction | `waiting`, `groups`, `show`, `compare`, `report` | planted sessions for each signal; targets and sessions of sets 1 and 2; pointers lead to a line that exists; set 2 graded again by a separate worker, at least 9 |
| 4. Real data | `make check-live` equal on closed days; two weeks of real sessions in under a minute on a quiet machine | ccusage and `jq` on real files, printing equal or not; the holdout checks; sets 3 and 4 scored once by the holdout worker |

At each gate the orchestrator merges into a fresh main, runs `make lint test` there, reads the code, and rewrites `STATUS.md`. After phase 3 the holdout checks run too. A holdout that fails is reported to the builder as the behaviour that is wrong, never as the check's code.

**What forces a rewrite:** a count that can't be made equal to its reference; two weeks that need more than two minutes; set 2 under 9; a holdout that shows ADR-001 can be read in two ways.

**Out of version 1:** a model that reads text, proposed fixes, a store, a page in the browser, other agents.
