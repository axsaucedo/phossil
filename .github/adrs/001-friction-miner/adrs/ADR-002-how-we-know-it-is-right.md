# ADR-002: how we know it is right

Status: approved in the owner's place, 2026-12-24.

Each check drives the program from outside, as a person would, and carries one label for where its expected answer comes from. `make test` prints the count of each.

| Label | The answer comes from |
|---|---|
| `program` | ccusage, run live on the same files |
| `data` | recorded real data, or the published answer keys |
| `os` | macOS: the sandbox refuses the network and every write |
| `ours` | our own rule, including made-up sessions whose answer we planted, and the search for marker text |

`jq` counts of a raw flag, such as `is_error`, are `program` only when they need no rule of ours.

**`make test`** runs in seconds on made-up sessions and on the published sets 1 and 2. **`make check-live`** compares with ccusage and `jq` on closed days of the real sessions and prints only the name of each comparison and whether it is equal. It is never part of `make test`.

**Tokens.** ccusage is the reference for Claude Code and Codex, and for Copilot when it is given closings alone. Where it is wrong is listed in `research/spikes/reference.md`, and those cases stay out of the comparison.

**Privacy.** `make run` and one check start the program in `sandbox-exec` with the network and all file writes denied. The output must equal the one from outside. A control in the same sandbox tries to connect and to write, and must fail. Made-up sessions hold marker text in messages, commands, outputs and broken records, and no output but `show --text` may hold a marker. `make lint` refuses imports that can open a connection or start a program.

**Holdouts.** `holdout/` is written by a worker who sees the intents and ADR-001 but not the code. Its answer-key sets 3 and 4 are scored once, at the end, by the published rubric, on `report` plus `show --text` for the 15 first groups. The stop: if set 2 falls below 9 of 16, version 1 drops the ranking and keeps the counts.
