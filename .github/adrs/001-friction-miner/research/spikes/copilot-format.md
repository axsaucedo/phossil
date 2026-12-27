# Copilot session format

Run on 2026-12-24 over real session files of several program versions. The counts stay out of this page, since they come from real sessions. Names come from the generated types in github/copilot-sdk and from the reader in agentsview.

```sh
python3 -I copilot-format/shape.py 30      # event types and fields
python3 -I copilot-format/copilot.py 30    # everything below
```

## Answers

- **(a) Fields.** Files are `session-state/<session id>/events.jsonl`. Project: `session.start`, `context.cwd` in all files, `gitRoot` and `repository` in many. Order: line order. Time never goes back, and `parentId` always names an earlier record. Call id: `toolCallId` on start and complete.
- **Subagents live in the same file.** All `subagent.started` records name the call that started them (`toolCallId`), and their records carry `agentId`. `parentToolCallId` is missing on many calls that do have `agentId`, so use `agentId`.
- **(b) Failure.** `success: false` marks some ended calls. It is not enough: other shell results have a non-zero exit code in `shellExecution.exitCode`, and all of them say `success: true`. The two groups do not overlap, so **the flag alone misses many**. The rule is: failed if `success` is false or the exit code is not 0.
- **How often the code is there.** Nearly all `bash` results have one, and some of `read_bash`. Of those without, most say the shell still runs, some say code 0 in their text, a few say nothing. `error.code` is always "failure" and tells nothing.
- **(c) Refusal.** `permission.completed` names the kind. The owner: `denied-interactively-by-user`. Nobody there to ask: `denied-no-approval-rule-and-could-not-request-from-user`. Some are cancelled. A rule: `denied-by-rules`, a hook or a content policy, none seen. **All that were seen are about access for an extension, not about a call.** All requests for a call were approved. So whether a refused call is also marked as failed can't be answered from this sample. In none of them does the record name a call.
- **(d) Stop.** `abort` is always "user_initiated". A few of them leave a call without an end. The record does not say if a person or a program did it.
- **Typed or injected.** Some `user.message` records have a `source` (system, memory, autopilot and others) and are injected. A few have no `source` and do have `agentMode`. Most have neither. Those can't be split into typed and started by a program with the fields we know. The safe rule is no `source` and no `agentId`, reported as "prompt" and not as "typed by the owner".
- **(f) Causes.** For the marked calls, the most frequent first: other, bad arguments, not found, timeout, permission, edit mismatch, network. For the non-zero exits: plain non-zero exit, not found, timeout, bad arguments, permission, edit mismatch. Nobody read the text to check these.
- **(g) Tokens.** Most files have `session.usage_record`, one per answer. A turn holds exactly one in nearly all cases, so tokens tie to a turn and to the calls of its answer. `agentId` on the record gives the subagent.
- **Shutdown totals run on over a resume.** `session.shutdown` equals the sum of the usage records so far in all cases that can be compared. Take the last one, never the sum. It is the fallback for files without usage records.
- **Copies.** One file repeats the records of another, with the same record ids, so its calls and output tokens would be counted twice. Count each record `id` once over all files. `providerCallId` is not a safe key: repeats inside one file have other token counts.
- **(h) Old files.** In all files the file date is within 0.1 seconds of the last record, so nothing rewrote them later. Resumes append: `eventCount` equals the number of records before it in all cases. Some folders have no `events.jsonl`, and whether it was deleted or never written is open.

## Waiting

- Start and end of a call are the timestamps of `tool.execution_start` and `tool.execution_complete`. Nearly all have an end.

The kinds: a shell with a sleep, a loop with a sleep, a status command, `read_bash` for a running shell, and `read_agent` for a subagent.

- **`ask_user` is the largest part of the call hours.** That is the agent waiting for the owner. It must be its own kind and stay out of every other sum.
- The union is a little below the plain sum inside each file, and further below it for `bash` over all files.
- Some `bash` calls are async or detached. Their end is not the end of the call. It comes as a `system.notification` of kind `shell_completed`.
- The page's rule, the same status command three times with nothing between, never fires. No file repeats one status command three times at all.

## What broke

- The first status rule counted `| tail` and `curl` as status checks and gave far too many. Only a command that starts with a status word counts now.
- Hook records carry no `permissionDecision` in any case, so they are no help with refusals.
- The hours include the one copied file, so they are a little too high.
