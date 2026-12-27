# Spike 1: is ccusage a fair reference for tokens?

Run on 2026-12-24 with ccusage 20.0.46, offline, inside the sandbox of the [privacy spike](privacy.md). Two scripts: [fixtures.py](reference/fixtures.py) gives ccusage made-up files with a known answer, [live.py](reference/live.py) compares a small counter with it on closed days of the real sessions. The rules were read in the ccusage source at tag `v20.0.46`, then tried on the made-up files.

| Agent | Our count equals ccusage | May it be the reference? |
|---|---|---|
| Claude Code | all days, all four numbers, subagents on each day | Yes, outside the cases listed below |
| Codex | all days with use | Yes, outside the case listed below |
| Copilot, both sources | few days | **No.** It counts many calls twice |
| Copilot, closings alone | all days | Yes, for tokens on the day a session closed |
| Copilot, telemetry alone | all days | Yes, for the calls the telemetry holds |

"Equal" says that two programs apply the same rule. The made-up files are what says the rule is right.

## Claude Code

- **Files:** every `.jsonl` at any depth under `projects/`, so subagents and workflows too.
- **One answer:** same `message.id` and same `requestId`, over all files. Without a request id, the session must match too.
- **Which record counts:** the one with the largest sum of the four numbers. If they are equal, the first. A record of the main session wins over one of a side chain.
- **Day:** the time of the record that counts, in the time zone of the system, or the one given with `-z`.
- **Synthetic answers:** counted in the totals, left out of the model list. All synthetic records here hold zero tokens.
- On the days compared the records of an answer never differ, so first, last and largest give the same count. Real data can't tell these rules apart. Only the made-up files and the source do.
- Counting every record gives far too much. Many answers are in more than one file, so the key has to work over files.

**ccusage is wrong when:**

| Case | What it does | Seen in the days compared |
|---|---|---|
| The last record is smaller than an earlier one | takes the larger | 0 answers |
| A resumed copy has no request id | counts it twice | 0 records with tokens |
| Any field in the line, even in a tool's input, is a null named `model`, `id`, `cwd` or one of eight more | drops the record | 0 answers lost |
| `cache_creation` is there with zeros, the total is not zero | writes 0 | 0 records |
| `--since` is given and the file time is over a day older than that date | skips the file | not measured |

## Codex

- **Files:** `sessions/` and `archived_sessions/`, the same file once.
- **Rule:** add `last_token_usage` of each `token_count`, but only when `total_token_usage` changed since the record before. The input holds the cached part, so take that off.
- **Compaction:** one made on the server has no `token_count`. Its tokens are in a `token_usage_record` with the same response id as the `compacted` record. Without this rule a day can be short of a part of its output.
- **Forks:** a fork can copy the counts of its parent, and ccusage takes them off. Some sessions name a parent here and none holds such a copy, so our counter leaves this out and is still equal. A made-up fork shows that ccusage handles it.

**ccusage is wrong when** the parent file of a fork is gone and the fork copied a single count. It counts the copy.

## Copilot

- **Files:** `session-state/*/events.jsonl` and `otel/`. From the first it reads only `session.shutdown`, whose totals run on over resumes, so the difference to the closing before counts. From the second it reads one row per call.
- **The double count:** ccusage is meant to drop telemetry that a closing covers. It matches them by session and model name. The telemetry names the answering model `claude-opus-4-6`, the closing says `claude-opus-4.6`, so nothing matches and both are added. A made-up pair gives exactly twice the tokens, and the right number when the names are equal. On real days, our closings plus our telemetry equal ccusage on most days, and exceed it on the others.
- **Way round:** give ccusage a `COPILOT_HOME` with a link to only one of the two folders. `live.py` does this, and both then agree with us on every day.

**Also wrong, whichever source:**

| Case | What it does | Seen |
|---|---|---|
| Never closed | the closings hold no tokens for it | a few sessions |
| Worked on day one, closed on day two | all tokens on day two | some sessions have answers on two days or more |
| Totals start again on resume | loses the second part | 0, no total ever went down |

Only some Copilot answers carry their own output tokens, and none carries input. So a share of tokens per group can't come from the session file alone. The telemetry has it per call, and nearly all calls name a session we have.

## Not tried

- Whether the numbers the agents write are what the provider billed.
- Copilot telemetry rows that are not finished chat spans. Leaving them out still agrees with ccusage.
- Days before the last 30. Closed days can still change if an agent rewrites or deletes an old file.
