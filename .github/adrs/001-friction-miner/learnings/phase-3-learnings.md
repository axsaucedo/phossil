# Learnings from phase 3

- 2026-12-24. **A slip under the privacy rule.** A timing command sent errors into a pipe and then the output to /dev/null. zsh sends the output to both, so rows of `calls` and `groups` for two weeks came onto the builder's screen: project names, targets and file names of sessions, but no message text. None of it is in the repository. Output of real data now goes to a file or to /dev/null with no pipe beside it.
- 2026-12-24. Quotes start anew inside `"$( )"`. The first reading of a command missed that, and quoted text could become a program name. No check had it until a made-up secret was put there. The count of waiting could not show it, since it did not change.
- 2026-12-24. The count written apart was wrong once and the product right: shlex takes the sign in `${#name}` for a comment, which hid one loop. The two readings now agree on the kind of waiting of all Bash calls.
- 2026-12-24. An answer and its calls can fall on two days. Tokens are shared out from the answers of the period, so groups, no call and calls without a signal always add up to the day totals. A call can then have fewer tokens than its answer gave.
- 2026-12-24. The commands of a Codex script name no script. Each is given to the last `exec` that began before it in the same turn. This is our reading.
- 2026-12-24. ADR-001 leaves open which line a `stopped` signal points to. It is the stop marker. A call marked as stopped with no marker after it gives no signal.
- 2026-12-24. ADR-001 leaves open the day of a correction. It is the day of its call, like every signal.
- 2026-12-24. ADR-001 says that a correction without names goes to the last edit, else the last command. Where the turn has neither, it goes to the last call. A turn without calls looks at all calls before it.
- 2026-12-24. A refusal of Copilot names no call, so it has no target and is in `refusals` only, not in `groups`.
- 2026-12-24. `cat`, `grep` and other programs that only read count as helpers too when another program did the work. Alone they are the target. `python -m NAME` and `bash FILE` are taken as starters of NAME and FILE.
- 2026-12-24. `show` takes several ids. The check on real sessions has to follow every pointer of every group, and one start per group would take hours.
- 2026-12-24. The key of `blind` names sessions for a file in which that file never fails. Session 1c7a4d2f shows its trouble as a failed `make lint`, and 2d8b5e30 is about the right package. The first form of the check was wrong there.
- 2026-12-24. On `blind` eight groups with one session and one event each share places 8 to 15, so names decide their order and one more would push a planted one out. A correction of the owner stands there beside a typo.
- 2026-12-24. Every waiting call is a signal, so polls and sleeps are most of all events on real sessions. The groups named after a kind of waiting stand high in the ranking for that reason. `--signal` is the way around them.
- 2026-12-24. `make test` took 70 to 85 seconds at a load above 80. Two checks at once bring it to about 43.
- 2026-12-24. Two weeks took 15 seconds of processor time and 325 MB before this phase, and take 22 seconds and 399 MB for `groups` now.
