# Walkthrough learnings

- 2026-12-25. A worker who did not write the walkthrough followed it from a fresh clone. All 15 steps ran as written and every number was right. The faults were in the claims around the commands, not in the commands.
- 2026-12-25. The text named three folders that the tool reads. It reads a fourth, `~/.codex/archived_sessions`. A list of what a private tool reads must come from the code.
- 2026-12-25. Two steps could look right while proving nothing: a 0 from `grep` when the report prints nothing, and a refused connection on a Mac that is offline. Both now have a control.
- 2026-12-25. "Streak" reads as if the command repeats. The rule counts failures of a tool such as `Bash`, whatever the command. The definition in the README is right but easy to misread.
- 2026-12-25. The report took 25 seconds in phase 4 and 37 seconds in the last run, both on two weeks of real sessions and on a shared, busy machine. The walkthrough gives both.
- 2026-12-25. Not taken: saying only once that the shader of ph is missing from the pictures. The brief asks for it under each one.
- 2026-12-25. Nobody has looked at the output in narrow terminals.
- 2026-12-25. The owner could not easily run relative commands. He works in many panes, so a command to paste names its full path and does not depend on the block before it.
- 2026-12-25. A `#` comment after a command works in a script and fails when it is pasted into zsh, where make takes the words as targets. The first reader ran the blocks as scripts and did not see it.
- 2026-12-25. `report` ends with a command that works only from the root of the repository. The walkthrough warns about it. The better fix is one line in `cli.py`, to print `make -C` with the full path. It is not done, since this round has no full check run.
