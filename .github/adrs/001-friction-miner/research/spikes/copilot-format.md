# Copilot session format

What the session files of Copilot hold, and where they mislead. Names come from the generated types in github/copilot-sdk and from the reader in agentsview.

```sh
python3 -I copilot-format/shape.py 30      # event types and fields
python3 -I copilot-format/copilot.py 30    # everything below
```

## Answers

- **(a) Fields.** Files are `session-state/<session id>/events.jsonl`. Project: `session.start`, `context.cwd`, at times with `gitRoot` and `repository`. Order: line order. Time never goes back, and `parentId` always names an earlier record. Call id: `toolCallId` on start and complete.
- **Subagents live in the same file.** All `subagent.started` records name the call that started them (`toolCallId`), and their records carry `agentId`. `parentToolCallId` can be missing on calls that do have `agentId`, so use `agentId`.
- **(b) Failure.** `success: false` marks a failed call. It is not enough: a shell result with a non-zero exit code in `shellExecution.exitCode` can say `success: true`, so **the flag alone misses failures**. The rule is: failed if `success` is false or the exit code is not 0.
- **When the code is missing.** A result of `bash` or `read_bash` without one can say that the shell still runs, or code 0 in its text, or nothing. `error.code` is always "failure" and tells nothing.
- **(c) Refusal.** `permission.completed` names the kind. The owner: `denied-interactively-by-user`. Nobody there to ask: `denied-no-approval-rule-and-could-not-request-from-user`. A request can also be cancelled. A rule: `denied-by-rules`, a hook or a content policy. **The record of a refusal names no call.** Whether a refused call is also marked as failed is open.
- **(d) Stop.** `abort` is always "user_initiated". It can leave a call without an end. The record does not say if a person or a program did it.
- **Typed or injected.** A `user.message` record with a `source` (system, memory, autopilot and others) is injected. One without it can have `agentMode`. Those with neither can't be split into typed and started by a program with the fields we know. The safe rule is no `source` and no `agentId`, reported as "prompt" and not as "typed by the owner".
- **(f) Causes.** Fixed words find: bad arguments, edit mismatch, network, not found, permission, plain non-zero exit, timeout. The rest is other. Nobody read the text to check these.
- **(g) Tokens.** `session.usage_record` is written once per answer, and a file can lack it. A turn mostly holds exactly one, so tokens tie to a turn and to the calls of its answer. `agentId` on the record gives the subagent.
- **Shutdown totals run on over a resume.** `session.shutdown` equals the sum of the usage records so far in all cases that can be compared. Take the last one, never the sum. It is the fallback for files without usage records.
- **Copies.** A file can repeat the records of another, with the same record ids, so its calls and output tokens would be counted twice. Count each record `id` once over all files. `providerCallId` is not a safe key: repeats inside one file have other token counts.
- **(h) Old files.** The file date is within 0.1 seconds of the last record, so nothing rewrites a file later. Resumes append: `eventCount` equals the number of records before it in all cases. A folder can have no `events.jsonl`.

## Waiting

- Start and end of a call are the timestamps of `tool.execution_start` and `tool.execution_complete`.

The kinds: a shell with a sleep, a loop with a sleep, a status command, `read_bash` for a running shell, and `read_agent` for a subagent.

- **`ask_user` is the agent waiting for the owner.** It must be its own kind and stay out of every other sum.
- The union is below the plain sum, inside a file and over all files.
- A `bash` call can be async or detached. Its end is not the end of the call. It comes as a `system.notification` of kind `shell_completed`.
- The page's rule, the same status command three times with nothing between, never fires.

## What broke

- The first status rule counted `| tail` and `curl` as status checks and gave far too many. Only a command that starts with a status word counts now.
- Hook records carry no `permissionDecision` in any case, so they are no help with refusals.
