# Plan

Approved in the owner's place on 2026-12-24, after a separate worker reviewed it.

Five phases. Each has one builder in one worktree, and ends in something that works. The checks of a phase are committed before the feature and are seen to fail first. The holdout worker never sees the code. From phase 3 on, its checks for a phase are merged, and its open questions are settled in ADR-001, before the builder of that phase starts. They include the ordinary ways to call the program, such as options before and after the command and `--days=7`.

**The real event comes first.** The first checks of phases 3 and 4 include one on real sessions, in `make check-live`, and not only made-up ones: every pointer of every group leads to a line that `jq` finds with the flag the group claims, streaks and hours equal a count made another way, and `report` equals the commands it is made of. It prints equal or not equal only.

| Phase | What works at the end | How it is verified |
|---|---|---|
| 1. Claude Code counts | `sessions`, `calls`, `refusals`, `tokens` for Claude Code; `make setup`, `run`, `test`, `check-live`, `lint`, `count` | session files counted by `find`, parents by their links; ccusage on made-up files and on closed real days; a `jq` count of `is_error` without copies equals failed, refused, stopped and not run together |
| 2. Copilot and Codex counts | the same four commands for all three agents | ccusage for Codex by day; for Copilot closings against totals of whole sessions, since a closing puts all tokens on its own day; `jq` for `success`, exit codes and command status |
| 3. Groups | `waiting`, `groups`, `show` | planted sessions for each signal; waits of parallel subagents that overlap; a known split of tokens over groups; pointers lead to the right line; set 2 graded once on the first complete output |
| 4. Compare and report | `compare`, `report` | two periods with unequal numbers of sessions; the page stays within 60 lines; the JSON of `report` equals the JSON of each command |
| 5. Close | nothing new | all holdouts; sets 3 and 4 scored once by the holdout worker; real sessions; `REPORT.md` |

**At every gate** the orchestrator merges into a fresh main, runs `make lint test check-live` and the holdouts that apply, reads the code and rewrites `STATUS.md`. The sandbox and marker checks run over every command that exists, from phase 1 on. Two weeks of real sessions are timed at each gate. A holdout that fails is reported to the builder as the behaviour that is wrong, never as the check's code.

**Set 2** has been seen once by the prototype. The first complete output of phase 3 is graded by a separate worker with the procedure of ADR-002. Any later score is called tuned.

**What forces a rewrite:** a count that can't be made equal to its reference; two weeks that need more than two minutes; set 2 under 9; a holdout that shows ADR-001 can be read in two ways.

**Out of version 1:** a model that reads text, proposed fixes, a store, a page in the browser, other agents.
