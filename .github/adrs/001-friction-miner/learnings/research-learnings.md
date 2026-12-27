# Learnings from research

- 2026-12-24. ccusage counts many Copilot calls twice: the telemetry and the closing record name the same model with a dot and with a dash, so nothing matches. It is a fair reference only when it reads one source at a time. The research page did not know this.
- 2026-12-24. The largest record of a repeated answer counts, and the key is the message id plus the request id over all files. Many answers are in more than one file. Live data can't tell first, last and largest apart, so made-up files have to.
- 2026-12-24. The plain scan of agent-friction has a published score of 9 of 16 on set 2. The research page gives that number as the target without saying it is theirs.
- 2026-12-24. A rule alone can't grade an answer key. Full points need someone to judge that the cause is named, so a score from a rule is a different measure and says so.
- 2026-12-24. RUN.md and the research page say Codex marks every call as completed. That is true of the model's own call records only. The session also has a `CommandExecution` item per command with a status and an exit code, counted twice by separate scripts with the same result. So Codex failures of commands have an outside check.
- 2026-12-24. Copilot's `success` flag misses many of the failed shell calls. The exit code beside it has the rest.
- 2026-12-24. "The same status command three times with nothing between" never fires for Copilot or Codex. Waiting shows up as sleeps, sleep loops and polls of a running shell. Waiting for the owner to answer is the largest part of Copilot's call hours and is its own kind.
- 2026-12-24. Session files copy records from each other in all three agents. Every count needs an id and one set over all files.
- 2026-12-24. The page counts shell time as a plain sum. Subagents and parallel calls make that far more than the real time, which is the union of all calls over one session tree. Hours are always a union here.
- 2026-12-24. Every refusal in Claude Code also carries the error flag, and so do calls that never ran. Failures are counted after both are taken out.
- 2026-12-24. A message marked as typed by a human can come from another agent that types into a terminal. The files can't tell, so the count of corrections is an upper bound.
- 2026-12-24. A good part of the failures have no cause that fixed words can name. The tool says "exit code only" for them and does not guess.
- 2026-12-24. Fixed rules get 10 of 16 on `blind2`, strictly graded, against 9 for the published plain scan. Both full scores come from the owner's own words shown on the right target, so evidence text matters more than finer categories.
- 2026-12-24. A group works best with the target as its key and the category as a column. One group per category spreads the same evidence over more rows.
