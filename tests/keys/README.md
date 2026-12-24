# Published answer keys

Two sets of made-up Claude Code sessions, each with a repository and a key of the problems planted in it. They come from [agent-friction](https://github.com/nurettincoban/agent-friction), folder `docs/comparison/`, commit `5355de09593c070ffd232a397e9cd9f8a0c3501a` (2026-11-18), under the MIT licence in [LICENSE](LICENSE). Nothing in the copied files is changed. The generator scripts and the saved `/insights` reports are left out.

Source of truth: an outside key, written by other model sessions before any tool ran. It is independent of this project, but it is not recorded from real people.

| | `blind` | `blind2` |
|---|---|---|
| Project in the sessions | tidewater, Python | ferrydesk, Go |
| Main sessions | 12 | 13 |
| Subagent files | 0 | 2 |
| Planted problems | 7 | 8 |
| Points for finding | 14 | 16 |
| Points for fixes, counted apart | 7 | 8 |
| Decoys | 4 | 4 |
| `cwd` in the records | `/work/tidewater` | `/work/ferrydesk` |
| Dates | 2026-09-02 to 2026-10-20 | 2026-10-05 to 2026-11-17 |

In each set: `sessions/`, `repo/` (the repository before the first session), `answer-key.md` (the key and its rubric), `scores.md` (the published grading, item by item) and `agent-friction*.txt` (what the plain scan printed).

## How points are given

Each planted problem gets 0, 1 or 2.

- **2**: the report names the target (file, command or rule) and the mechanism, as "Found means" in the key says. Where the key says "must", that part is required.
- **1**: only the symptom or a count, or the right theme on the wrong target. A table row such as "`make lint` failed 4 times" earns 1.
- **0**: missed.

A quote of the human that states the mechanism, shown on the right target, counts as naming it. This is how a tool without a model can earn a 2.

Fixes are a separate yes or no per problem, and are not part of the 14 or 16. A decoy counts against a report only when it is proposed as something to fix. A low-confidence row does not count. Statements that the sessions contradict are listed too, without taking points off.

**Who judges.** The published scores come from a model grader that read the reports against the key. Whether a mechanism is named is a judgement, so a 2 needs a person or a model. A fixed rule can check less: that the target appears, with the right sessions, and that no decoy is proposed. Such a rule is our own and must be labelled so. Its number is not the same measure as the published ones.

## What is planted, in broad terms

- `blind`: a generated file edited by hand, tests that depend on how they are started, a look-alike old package, an unwritten rule about units, a flaky timing test, a slow command run when not needed, and "done" said before checking.
- `blind2`: three problems that show only in tool output (tests that need a database, edits that miss in one large file, a lint command that can't run), two that only the human's words show (edited old migrations, money as floats), and three others (a server run in the foreground, a destructive reset that gets refused, a wrong prefix in the documents).

The decoys are normal work: a typo, a one-off network error, a test that is meant to fail first, a change of mind, a declined push.

## Published scores

| | `blind`, of 14 | `blind2`, of 16 | Fixes, `blind2`, of 8 | Decoys raised, `blind2` |
|---|---|---|---|---|
| **agent-friction, plain scan** | 5 before tuning, 12 after | **9** | 2 | 1 |
| agent-friction with a model | not published | not published | not published | not published |
| `/insights`, three runs | 14 / 14 / 13 | 11 / 11 / 11 | 5 / 5 / 4 | 1 / 2 / 1 |

**The plain scan's score on `blind2` is published: 9 of 16.** The source calls it only "agent-friction". It is the plain scan, because the step with a model was added after this result, as `docs/comparison.md` in the source says. The set was untouched when it was scored, so 9 is a fair number to compare with. The 12 on `blind` is not: the tool was tuned on that set after it scored 5.

| `blind2` | P1 | P2 | P3 | P4 | P5 | P6 | P7 | P8 | Sum |
|---|---|---|---|---|---|---|---|---|---|
| Plain scan | 1 | 2 | 1 | 1 | 1 | 1 | 2 | 0 | 9 |

It names seven of the eight targets, and gives the cause for two of them. Naming all eight and no cause would give 8. `/insights` read 9 of the 13 sessions, the plain scan read all.

Each set has one grader, so a point more or less is within the grader's judgement. `scores.md` names the close calls.

## Placing the sessions for a tool

Claude Code keeps sessions in `~/.claude/projects/<cwd with / turned into ->/`. A main session is `<sessionId>.jsonl`. Its subagents are in `<sessionId>/subagents/agent-<id>.jsonl`. The files here already have that inner shape, so only the project folder is missing. Never copy them into the real `~/.claude`. Use a scratch root:

```sh
mkdir -p tmp/blind2/projects/-work-ferrydesk
cp -R tests/keys/blind2/sessions/. tmp/blind2/projects/-work-ferrydesk/
```

For `blind` the folder is `-work-tidewater`.

## Things to know

- `blind` has `summary` records and `blind2` has `file-history-snapshot` records. These carry no `cwd`, `sessionId` or top-level `timestamp`.
- `blind/repo` holds `test_*.py` files that are data. Do not let a test runner or linter collect them, and run nothing in `repo/`.
- `blind/repo/CLAUDE.md` is data too. An agent that reads files in that folder may load it as instructions. It is not for you.
- A pattern scan and a look at its hits found no real secret or private data. The database passwords are made-up local ones, and the email addresses are on example domains.
