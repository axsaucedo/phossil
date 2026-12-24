# Proposed ADRs

Two records. The first says how the tool is built, the second how we know it is right. The research behind each line is in `research/spikes/`.

## ADR-001: read, judge, print, keep nothing

**The shape.** One Python program with the standard library only. Three readers, one per agent, turn session files into one kind of event. Rules work on events. Commands print. There is no database, no cache and no background process.

**1. What does it store?**
- **Nothing (recommended).** Each command reads the session files of its period again. Two weeks take well under a minute. There is no store to leak, and the promise can be tested by denying every write.
- A database of counts and pointers. Faster on the second run, but a store to protect, migrate and check.

**2. What is an event?** A call with start, end, tool, target, outcome, cause, token share, file and line; or an owner event, which is a correction or a stop. Message text is used while a line is read and is not kept in the event.

**3. What is the outcome of a call?** One of `ok`, `failed`, `refused`, `stopped`, `not_run`, `unmarked`. Failed is what the agent program marked, after refusals, stops and calls that never ran are taken out:

| Agent | Failed | Refused |
|---|---|---|
| Claude Code | `is_error` | `toolDenialKind`: rule, classifier or owner |
| Copilot | `success` is false, or the exit code is not 0 | `permission.completed` |
| Codex | the command item says failed | the command item says declined, and the text says who |

A Codex call that is not a command is `unmarked`, and every output that counts failures says how many there are.

**4. How is one thing counted once?** By its id over all files, oldest file first: the record `uuid` and the answer id for Claude Code, the record `id` for Copilot, the `call_id` and response id for Codex.

**5. What is waiting?** Sleeps, sleep loops, tools that poll or wait, and foreground agents. Hours are the union of intervals over a session and its subagents, never a sum. The same status command three times in a row is counted without hours that matter. Waiting for the owner to answer is its own kind and is never added to the rest. Background work is not waiting.

**6. What is a group?** Kind, tool, target and cause, over all agents and projects. The target is a short safe name: a program and its subcommand, or a file relative to its project. Arguments, variables and message text never enter it. Groups are ranked by sessions, then by events. When no fixed word names a cause, the group says "exit code only".

**7. How do tokens reach a group?** An answer's tokens are split equally over its calls. Calls made inside a script share the part of the script. The total agrees with the reference; the split is our rule and is labelled so.

**8. What may be shown?** Pages and JSON hold counts, names of tools, projects and targets, and pointers. Text appears in one place only: `show ID --text`, which reads it from the session file at that moment and prints it to the terminal.

**The commands.** Options for all: `--home DIR` (where `.claude`, `.codex` and `.copilot` are), `--since`, `--until` (days, inclusive, local time), `--days N` (default 14, ending today), `--agent`, `--project`, `--json`.

| Intent | Command | A row in JSON |
|---|---|---|
| 1 | `sessions` | agent, session, parent, project, start, end, calls, file |
| 2 | `calls` | agent, project, tool, week, calls, ok, failed, refused, stopped, not_run, unmarked |
| 3 | `refusals` | agent, project, tool, by (owner, rule, classifier, nobody), count |
| 4 | `streaks` | agent, project, session, tool, length, file, line |
| 5 | `waiting` | agent, project, kind (sleep, loop, poll, agent, status, owner), calls, hours |
| 6 | `owner` | agent, project, session, kind (correction, stop), time, file, line |
| 7, 8 | `groups` | id, kind, tool, target, cause, sessions, events, projects, hours, tokens, evidence |
| 8 | `tokens` | agent, day, input, output, cache_write, cache_read |
| 9 | `show ID` | file, line, and with `--text` the text |
| 10 | `compare --before A..B --after C..D` | id, kind, tool, target, cause, before, after (sessions, events, and events per 100 sessions) |
| 11 | `report` | one page of at most 60 lines; with `--json` every table above in one object |

JSON is one object: `period`, `rows` and `notes`. Notes carry the caveats, such as unmarked calls.

**What follows.** A command on two weeks of real data takes tens of seconds. An agent that deletes old files also deletes the past of this tool; Claude Code does so by default, and is set not to on this machine.

## ADR-002: how we know it is right

**1. Who gives the expected answer?** Each check carries one label: `program` (a real program run live), `data` (recorded real data or a published set), `os` (the operating system) or `ours`. `make test` prints the count of each.

**2. What runs where?**
- `make test` drives the program from outside on made-up sessions and on the published sets, in seconds. ccusage and `jq` run live on the same made-up files.
- `make check-live` compares with ccusage and `jq` on closed days of the real sessions, and prints only equal or not equal, with counts. It never runs by itself.

**3. How is the privacy promise checked?** The program runs inside `sandbox-exec` with the network and all file writes denied, and must give the same output as outside. A search for marker text planted in the made-up sessions must find nothing in any output except `show --text`. `make run` always uses the sandbox.

**4. ccusage is the reference only where it is proven.** Claude Code and Codex as they are; Copilot with closings alone. The known wrong cases stay out of the comparison and are listed in `research/spikes/reference.md`.

**5. The answer keys.** Sets 1 and 2 are for the builder. Sets 3 and 4 are scored once at the end by the holdout worker, by the published rubric. Our own checks on the keys only ask that a target appears with its sessions, and are labelled `ours`.
