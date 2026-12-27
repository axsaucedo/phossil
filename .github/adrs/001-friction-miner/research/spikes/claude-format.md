# Spike 2: the Claude Code format

Run on 2026-12-24 over real session files of several versions of Claude Code. The counts stay out of this page, since they come from real sessions. Scripts are in [claude-format](claude-format/). They print counts and names from fixed lists only. Run one with `python3 <script> [days]`.

Names for the fixed lists come from the published Claude Code program and from the source of agentsview.

## What held

**Fields (a).** Every user and assistant record has `cwd`, `timestamp`, `uuid`, `parentUuid`, `sessionId` and `version`. A call is a `tool_use` block with `id`. Its result is a `tool_result` block with `tool_use_id`. Nearly every call has a result, and no result lacks its call. Project is the `cwd` of the record, not of the file: some files change it.

**Subagents (a).** They live in `<project>/<session>/subagents/agent-<id>.jsonl`. A `.meta.json` beside each names the call that started it in `toolUseId`. That links every subagent. `toolUseResult.agentId` misses a few. The session is the parent folder.

**Failures (b).** `is_error: true` marks a failed result. False and missing both mean no error.

**Refusals (c).** `toolDenialKind` says who refused, on the same record as the result. All such results also carry `is_error: true`, so they are counted twice unless they are taken out of failures first.

| `toolDenialKind` | Who |
|---|---|
| `permission-rule` | a rule |
| `automode-blocked` | the automatic classifier |
| `user-rejected` | the owner |
| `interrupted`, `cancelled` | a stop, not a no |
| `automode-unavailable` | the classifier was down |

The field is seen in most versions. No refusal was found by its text alone in the others. Text is a weaker sign: many rule refusals have no wording we know.

**Stops (d).** A user record whose text starts with `[Request interrupted by user`. Some of them are inside subagents.

**What the owner typed (d).** Two places, both needed:

- a user record in a main session, `origin.kind` is `human`, `entrypoint` is `cli`, not `isMeta`, no `tool_result` block, and not a stop marker or a program tag such as `<command-message>`
- an attachment of type `queued_command` with `origin.kind` `human`, typed while the agent worked. Such messages are only there. None of them also appears as a user record.

Everything else is injected: `task-notification`, `peer` and `coordinator` origins, meta records, compaction summaries, and all text in subagents.

**Tokens (h).** One `message.id` is one answer. Its records all repeat the same usage. Summing records gives far too much. The rule: count each `message.id` once, split its tokens equally over its distinct calls, and put answers without a call in a group named "no call". The shares add up to the total exactly. Most output tokens are in answers with a call.

**Old files (i).** `cleanupPeriodDays` decides how long files are kept, and the default setting deletes them. A few files changed more than a day after their last record, spread over many days. There is no sign of a mass rewrite.

## What broke

- **Records are copied between files.** Many records repeat a `uuid` seen elsewhere. Only some carry `forkedFrom`. Most are whole subagent files copied under another session. The reader has to drop repeated `uuid` values over all files, oldest file first.
- **Calls inside calls.** Some calls are made by a `REPL` script. Each is a record of its own with model `<synthetic>`, no tokens, and the outer call in `ranByToolUseId`. They are real calls and count for failures. Their token share has to come from the outer call. `tokens.py` does not do that yet.
- **The flag is not the whole truth.** Some unflagged shell results have a line that reads as an error, by a loose pattern. Some web answers have a code of 400 or more. Some background tasks end as failed, which is only told in a later notice.
- **The flag is also too wide.** Some flagged results say the call was not run, mostly because a message came first. Some were blocked by the program, with no `toolDenialKind`. Neither is a failure of the work.
- **Lines are not in time order.** Some records are older than the line before. Sort by `timestamp`, then by line.
- **A no and a stop at the prompt look the same.** Both give `user-rejected`. No refusal that was seen carried a typed reason.
- **"Human" can be an agent.** Some longer typed messages also stand word for word in a shell command of an agent, so an agent typed them into a terminal. Origin does not show it.

## A rule for corrections (e)

Look at the first 300 characters of a typed message, in any case. It is a correction if it starts with no, stop, wait, wrong, not right, don't, undo or revert, or holds "I said", "I meant", "I asked for", "you didn't", "you forgot", "why did you" or "still not", "still broken". The exact patterns are in `owner.py`.

A small part of the messages match, and fewer are left after dropping the first message of a file, messages over 600 characters, and replies to a question by the agent. "Actually" and "instead of" are the weakest words. Nobody read the messages, so how many are true corrections is unknown. Few come right after a stop. English only.

## A cause key (g)

Key: tool name plus the first category that matches, in the order in `calls.py`. Refusals are out. The categories, the most frequent first: not found, exit code only, not run, check failed, other, timeout, exception, permission, edit mismatch, blocked by the program, syntax, network, bad call.

"Exit code only" and "other" say nothing about cause, so a good part has no real cause. Some results match more than one category, so the order matters. Bash makes most failures, so the tool name alone splits little.
