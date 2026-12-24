# Learnings from phase 4

- 2026-12-24. The denominator of `per_100` can be read in two ways. A subagent can work on a day on which its main session is silent, and `sessions` then lists no main session. Here every main session counts that has a record in the period, itself or through a subagent, or a call in the project asked for. So no rate is over 100.
- 2026-12-24. ADR-001 does not say what `period` holds for `compare`. It is an object with `before` and `after`, each with `since` and `until`. The two may overlap.
- 2026-12-24. A period without sessions gives zeros, which look like an improvement. The page says that they are none. JSON does not.
- 2026-12-24. ADR-001 gives `compare` no order for equal changes. They are ordered by name.
- 2026-12-24. Two planted answers were wrong and the program was right: three failures in a row are a streak too, and two published session files are of subagents.
- 2026-12-24. An old check wanted "3 Codex calls" on the page. The note is now called "unmarked Codex calls", so the check wants those words. The number is the same.
- 2026-12-24. The widest line of the page had 249 characters on two weeks of real sessions, though the page had 55 lines. A limit on lines alone does not make a page readable. No made-up session showed it.
- 2026-12-24. A session that still runs has a later end each time one looks, also for a closed period. The check on real sessions leaves such an end out, and records that can't be read, since a running agent writes half lines.
- 2026-12-24. A script of the builder committed a change before its checks were read, and one had failed. The commit was made anew with the check and a true body. A commit now runs only when the checks pass.
- 2026-12-24. The page of report on two weeks takes 25 seconds, as long as one command, since the files are read once.
