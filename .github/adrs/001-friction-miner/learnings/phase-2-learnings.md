# Learnings from phase 2

- 2026-12-24. ccusage does not follow a link to the folder of a Copilot session and then counts nothing. It follows a link to `session-state` itself and to `events.jsonl`. The live check links the files.
- 2026-12-24. ADR-001 can be read in two ways for a Codex `exec` that says "Script completed". The table counts only commands as ok, so it counts as unmarked. The spike called it decided. The note on calls without a mark is large for this reason.
- 2026-12-24. The number of Codex calls without a mark is an entry in `notes` with `file` and `line` null, `error` "UnmarkedCodexCalls" and a `count`. It covers the calls of the period, project and agent asked for, and includes calls that never ended. ADR-001 does not give its form.
- 2026-12-24. A Copilot refusal has no tool and is not a call. It shows in `refusals` only, so `refused` in `calls` stays 0 for Copilot.
- 2026-12-24. `permission.completed` of Copilot can carry a `toolCallId`. A denied one with an id would still show without a tool.
- 2026-12-24. A Copilot answer to a permission of kind `cancelled` is not counted as a refusal. ADR-001 does not name it.
- 2026-12-24. In Copilot, a subagent can be started by another subagent. The call that started one gives the parent.
- 2026-12-24. The copy of a Copilot session has the record ids of its origin, also on the first record, but its own session id there. Nothing in it says that it is a copy, so the file that ends first is the origin.
- 2026-12-24. Every Codex subagent also carries `forked_from_id`. Totals that its file repeats from the parent are left out, as ccusage does.
- 2026-12-24. Codex items for file changes and MCP calls are not counted. ADR-001 names commands only. Compressed Codex files are not read either.
- 2026-12-24. The published sets hold refusals in words. The check that said they hold none had to change with ADR-001.
- 2026-12-24. Usage records use names of tools as keys. A key of a record is data and is printed only when it is on a list.
- 2026-12-24. Two weeks of all three agents take 20 seconds on a busy machine.
