# ADR-001: read, judge, print, keep nothing

Status: approved in the owner's place, 2026-12-24.

friction is one Python program that uses only the standard library. Three readers turn the session files of Claude Code, Copilot and Codex into calls and owner events. Rules turn those into signals. Commands count and print them. It keeps no database, no cache and no log. Each command reads the files of its period again, and opens them for reading only.

```text
src/friction/read/    claude.py, copilot.py, codex.py
src/friction/         rules.py (signals, causes, targets), tables.py (what each command counts), cli.py
```

## Calls

A call has an agent, session, project, tool, target, start, end, outcome, cause, token share, and the file and line of its start and its result. Text is used while a line is read and is not kept.

| Outcome | Claude Code | Copilot | Codex |
|---|---|---|---|
| refused | `toolDenialKind`: `permission-rule` by rule, `automode-blocked` by classifier, `automode-unavailable` by nobody, `user-rejected` by owner. Older files lack the field: then a flagged result that starts with "The user doesn't want to proceed" or "The user doesn't want to take this action" is by owner | not seen on a call | command status `declined`: owner if the text says "rejected by user", classifier if "automatic approval review", else rule |
| stopped | `toolDenialKind` `interrupted` or `cancelled` | none | none |
| not_run | flagged, and the text starts (after an optional `<tool_use_error>`) with "This call has not run", "This code was not run" or "Blocked" | none | none |
| failed | `is_error` is true and none of the above | `success` is false, or `shellExecution.exitCode` is not 0 | command status `failed`; an `exec` whose output starts with "Script failed" |
| unmarked | no result in the file | no end in the file | any other call that is not a command, since Codex always says "completed" |
| ok | the rest | the rest | command status `completed` |

The first row that fits decides. A Codex `exec` script and the commands it ran are separate calls; the tool of a command is `command`.

**Counted once.** Records repeat between files. A record counts where it is first met, files ordered by the time of their first record: by `uuid` in Claude Code, `id` in Copilot, `call_id` or item id in Codex.

**Period.** A call belongs to the local day it starts on. Files last changed before the period are not opened. A week is named by its Monday.

**Names.** A session is its id. A subagent is a session of its own whose `parent` is the session that started it. The project is the last folder of the working directory of the record; for a path inside `.github/worktrees` or `.claude/worktrees` it is the repository. `file` is relative to `--home`.

**Reading details.** `week` and `day` are `YYYY-MM-DD`. Times are ISO with an offset. Lines count from 1, blank ones too. The id of a Claude Code subagent is its file name without `agent-`. A session is listed when any of its records falls in the period. If two files start at the same time, the one whose last record is older counts as the original. Records that can't be read are listed in `notes` by file, line and error type. A note about something else has no file or line, a fixed name in plain words as its `error`, and a `count`: `unmarked Codex calls`, `output tokens of no call`, `output tokens of calls without a signal`. That one is large, since a Codex script that ended says nothing about the work in it; its commands are marked. A refusal with nobody there to ask is by `nobody`. A Copilot permission that was cancelled is no refusal.

## Tokens

An answer counts once, and its tokens are split equally over its calls. When a call is a script that made other calls, those share its part equally and the script keeps none. Codex ties tokens to a turn, so there the split is over the calls of the turn. What belongs to no call is named in the notes of `groups`. The totals per day are compared with ccusage. The split is our own rule, so `groups` labels it as an estimate. Groups count output tokens.

## Signals

| Signal | Rule |
|---|---|
| `failed`, `refused` | the outcome of the call |
| `masked` | a shell call that is not marked failed, though its output has a line that starts with `FAIL`, `--- FAIL`, `FAILED `, `make: ***`, `panic: ` or `Traceback (most`; not for commands that only read, such as `cat`, `git` and `grep` |
| `streak` | three or more failed calls of one tool in one session, in order of time. Only an `ok` of that tool ends it. One signal per streak, on its first call. The whole file is judged, and the streak belongs to the day of its first call |
| `waiting` | see below |
| `stopped` | the owner interrupted. On the last call before it, once, also when that call is marked as stopped. Claude Code: the stop marker. Copilot: `abort`. Codex: `turn_aborted` in a `cli` or `vscode` session. A program can cause these too, so the count is an upper bound |
| `corrected` | the owner corrected. On the call it is most likely about: the one refused or stopped just before, else the one of that turn whose target shares most names with the message, else the last edit, else the last command. Its pointer is the owner's message, and `--text` prints that message |

**Owner messages.** Claude Code: a user record in a main session whose origin is human or absent, or a queued command with origin human; not a meta record, a tool result, a summary or a program tag. Records with an `entrypoint` other than `cli` are left out. Codex: a `UserMessage` item in a `cli` or `vscode` session. Copilot: a `user.message` without `source` and without `agentId`.

**Corrections** are found in the first 300 characters, in any case. The message starts with no, nope, not, stop, wait, hold on, wrong, don't, do not, undo or revert, or it holds "I said", "I meant", "I asked", "you didn't", "you forgot", "why did you", "still not", "still broken" or a close form of these. It is not the first message of the session, not longer than 600 characters, and not a change of mind such as "scratch that". The first message after a stop always counts, a change of mind too. A curly apostrophe is read as a straight one. The files can't tell an owner from an agent that types into his terminal, so the count is an upper bound, and says so.

**Waiting.** The kind is the first that fits: `owner` (`AskUserQuestion`, `ask_user`, `request_user_input`), `loop` (a shell loop that holds a sleep), `sleep`, `poll` (`Poll`, `TaskOutput`, `BashOutput`, `Monitor`, `read_bash`, `read_agent`, `wait`, `wait_agent`, or a command such as `ph wait`, `gh run watch`, `--watch`, `tail -f`), `agent` (a subagent in the foreground), `status` (the same command three times in a row with nothing else but waits between, none of them failed). Hours are the union of the spans over a session with its subagents. Rows overlap, so they are not added up: `all` is a row of its own, without `owner`. A call in the background is not waiting; a Copilot `task` is in the foreground unless its mode is background. `status` is a row of `waiting` only and gives no signal.

**Causes** are the first fixed word list that matches the first 4,000 characters of a failed result, in this order: bad call, edit mismatch, too large, timeout, syntax, permission, network, not found, check failed, exception. If none matches, the cause is `exit code only` for a shell call and `other` for the rest. It is a label for the symptom. The tool never claims to know why.

## Groups

A group is a kind (`shell`, `edit`, `read`, `tool`) and a target, over all agents and sessions. Its signals and causes are columns, not groups of their own. It is ranked by sessions, then by events, then by name. Waiting without a more telling target goes to a group of kind `waiting` named after its kind of waiting. Here a session is a main session together with its subagents. `events` counts signals, so a call with two signals counts twice; hours and tokens count each call once. The id is the first 8 characters of the SHA-256 of kind and target joined by a tab.

**The page of `report`** lists first the groups that have a signal other than `waiting`, in the order of `groups`, each with its id so that `show` can follow. Waiting has its own part, by kind and hours. Seven of ten events on real sessions are waits, and they would hide the rest. `groups` and all JSON stay complete.

**`compare`** puts the largest change of per_100 first, whichever way it goes. `--days`, `--since` and `--until` do not go with it and end with exit code 2.

**Targets are safe short names.** For a shell command: the program that does the work, without its folder. Of several in a row it is the last that is not a helper such as `cd`, `echo` or `sleep`. What only starts another program is skipped: `sudo`, `time`, `timeout 60`, `env`, and `bash -c`, whose text is read as a command. Options before the second word are skipped with their values, so `git -C DIR push` is `git push`. A sleep loop, or a command of helpers alone, has no telling target. Variables, options, arguments, and the parts after a pipe are dropped. A second word is added only for programs on a fixed list (`git`, `make`, `go`, `docker` and the like) and only if it is a plain lower-case word. A program with any other sign in its name is `other`. For a file: the project and the path inside it, or `outside` when it is elsewhere. In a worktree the path starts at the worktree, so all checkouts of a project share a group. For the rest: the name of the tool.

## Commands

Options for all, before or after the command: `--home DIR` (default: the home folder; holds `.claude`, `.codex`, `.copilot`), `--since DAY`, `--until DAY` (inclusive), `--days N` (14, ending today), `--agent claude|copilot|codex`, `--project NAME`, `--json`. `--signal NAME` shows only groups that have the signal, with their numbers whole.

| Intent | Command | A row in JSON |
|---|---|---|
| 1 | `sessions` | agent, session, parent, project, start, end, calls, file |
| 2, 3 | `calls` | agent, project, tool, week, calls, ok, failed, refused, stopped, not_run, unmarked |
| 3 | `refusals` | agent, project, tool, by, count. Copilot's refusals name no call, so `tool` is null |
| 5 | `waiting` | agent, kind, calls, hours |
| 8 | `tokens` | agent, day, input, output, cache_write, cache_read |
| 4, 6, 7, 8 | `groups [--signal NAME]` | id, kind, target, sessions, events, signals, causes, agents, projects, hours, tokens, evidence |
| 9 | `show ID [--text]` | signal, session, file, line, and with `--text` text |
| 10 | `compare --before A..B --after C..D`, days, inclusive | id, kind, target, before, after: each sessions, events and per_100 (sessions with the group per 100 main sessions of the period); a side without the group holds zeros |
| 11 | `report` | at most 60 lines; with `--json` an object with `period`, `notes` and the rows of each command above under its name, except `show` and `compare` |

JSON is one object with `period`, `rows` and `notes`. `signals` and `causes` map a name to a count, `evidence` is a list of file and line, at most five; `show` lists all, with the id of the subagent where it was one. A wrong argument ends with exit code 2, and so do `--days` together with `--since`, a `--since` after `--until`, and a `--home` that does not exist; an unknown id with 1.

## What may be shown

Pages and JSON hold counts, tool names, targets, projects and pointers. Message text appears in one place, `show ID --text`, which reads it from the session file at that moment and prints it with control characters escaped. A record that can't be read is counted, and its file, line and error type are listed. The error's own message is not, since it can quote the record. The program never imports `socket`, `subprocess` or anything that uses them.

## What follows

Two weeks take tens of seconds. A tool that keeps nothing also forgets what the agents delete: Claude Code deletes old sessions by default, and is set not to on this machine.
