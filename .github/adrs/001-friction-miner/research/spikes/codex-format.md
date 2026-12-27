# Codex session format

Run on 2026-12-24 over real session files of several program versions. The counts stay out of this page, since they come from real sessions. All files use the "paginated" history mode. The older "legacy" mode is not in the sample, so nothing here is shown for it. Field names come from the source of openai/codex.

```sh
python3 -I codex-format/shape.py 30    # record kinds and fields
python3 -I codex-format/codex.py 30    # everything below
```

## Is every call marked as completed?

For the model's own records, yes: every `custom_tool_call`, `function_call` and `message` record says "completed". That status says the model finished writing the call. It says nothing about the result.

For the session, no. `event_msg/item_completed` holds a `CommandExecution` item for each command, with `status`, `exit_code` and `duration`. Most commands are completed with exit code 0. A few are failed, with a code above 0 or with -1. Status and exit code never disagree. **So Codex has an outside truth for failed commands, and the page is wrong to say it has none.**

## Answers

- **(a) Fields.** Files are `sessions/YYYY/MM/DD/rollout-<time>-<id>.jsonl`. Project: `session_meta.cwd` (rarely differs from `turn_context.cwd`). Order: `ordinal` rises in all files and time never goes back. Call id: `call_id`. Parent: `session_meta.parent_thread_id`, set in the files of subagents, and all parents are in the sample. A child file has a second `session_meta`, which is the parent's, so only the first one counts.
- **(b) Failure.** One `exec` call by the model is a script that can run many commands. Nearly all `exec` results say "Script completed", and some of those hold a failed command. The first line of the output rarely says "Script failed". Count commands from `item_completed` and scripts from the first line. Other calls (`spawn_agent`, `send_message`) carry no mark, so a few results can't be decided.
- **Command to call.** The id of a command is never the `call_id` of a model call. By time, most commands fall inside one `exec` call. The others fall outside all of them, and why is open. All failed ones fall inside. `turn_id` ties every command to a turn that has `exec` calls.
- **(c) Refusal.** None in the sample: most turns run with approval "never". From the source only: a refused command has status "declined", and the text says "rejected by user", "rejected by configuration" or "automatic approval review denied the action". A comment in the source says some failures that are not the user's may be reported as declined too. So the text is needed, and this rule is untested here.
- **(d) Stop.** `turn_aborted` with reason "interrupted" appears mostly in subagents and in `exec` runs started by a program, and rarely in sessions a person can sit at (cli, vscode). It is not proof that the owner stopped anything. Only the last kind are candidates.
- **Typed or injected.** `role: user` is not enough: many such records are AGENTS.md text and a few are environment context. The `UserMessage` item leaves these out. It appears in `exec` runs, in cli and in vscode. Only the last two can be typed by the owner. A subagent has none.
- **(f) Causes.** Fixed words over the output of the failed commands find, the most frequent first: plain non-zero exit, not found, permission, timeout, bad arguments, network. No edit mismatch. Looking only at the last 300 characters finds fewer for permission and none for timeout. The words often come from the text a command printed, not from its error. Nobody read the text to check.
- **(g) Tokens.** `token_usage_record` has one row per answer, with `turn_id` and `response_id`: no repeat, all for the file's own thread. A turn is as close as they get to a call. `token_count` holds a running total, so it must not be summed. It sometimes repeats the same total.
- **Copies.** A child file repeats some of its parent's calls, so a few model calls are copies. Commands and token rows are not repeated. Count calls once per `call_id`.
- **(h) Old files.** In all files the file date equals the last record, so nothing rewrote them later. A compressed form (`.jsonl.zst`) exists in the source and is not in the sample.

## Waiting

- A command has `started_at_ms` and `completed_at_ms` on its item, and they agree with `duration` within half a second for nearly all.
- Found: commands with a sleep, loops with a sleep, and status commands, which are the most. A `wait` call polls a running script. `wait_agent` is rare.
- Waiting is small here, and most of it is status commands.
- The page's rule, the same status command three times with nothing between, never fires. Even with other calls between, no file repeats one status command three times.
- Inside a file the plain sum and the union of model calls are equal. Over all files the union is smaller, since sessions run side by side.

## What broke

- The first status rule counted `| tail` and `curl` as status checks and gave far too many. Only a command that starts with a status word counts now.
- `FileChange` and `McpToolCall` items exist in the source and not in the sample, so failed edits and MCP calls are not tested.
