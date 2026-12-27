# Walkthrough of version 1

This is about `friction`, version 1, which is frozen. For the viewer `sessions` and the friction skill start with [GETTING-STARTED.md](GETTING-STARTED.md).

## What it is

`friction` reads the session files that Claude Code, Copilot and Codex keep on your Mac and shows where work goes wrong: what fails again and again, what is refused, what the agents wait for, and what you had to correct. It is for one person who runs many agents and wants to know what to fix first. It counts by fixed rules and uses no model. Tokens are checked against ccusage, the raw marks of failed calls against `jq`, and the groups against published answer keys, where they score a modest 6 of 16. The rest is checked against our own written rules.

## How it is built

![Session files of three agents flow through three readers, one set of rules and the tables to a page or JSON, all inside a sandbox](docs/walkthrough/00-architecture.svg)

*A diagram, drawn by hand from the code.*

Each agent has its own reader, which turns its files into the same small records: calls, answers with tokens, and events from you. `src/friction/rules.py` gives each call a target such as `make lint`, a symptom and its signals. `src/friction/tables.py` counts and groups them. `src/friction/cli.py` prints a page or JSON.

State lives only in the agents' own session files. The tool stores nothing and reads them again each time. A group keeps the file and line of its evidence, not the text, and `show --text` goes back there.

macOS runs it in a sandbox that refuses the network and every file write. There is no database, no background process, no model and no Python package to install, on purpose.

## Set up

You need macOS with `make`, `git` and Python 3 (checked with 3.13). `jq` and `ccusage` (checked with 20.0.46) are needed for steps 10, 12 and 15 and for some commands on your own sessions. This Mac has them all, and the checkout is there: `friction-miner`. On another Mac, run `git clone git@github.com:axsaucedo/friction-miner.There, also change the path of `ccusage` in step 10 and the one at the top of `docs/walkthrough/render.py`.

```sh
make -C friction-miner setup
make -C friction-miner demo
```

There is nothing to build, and each command takes under a second. `setup` says what is missing and installs nothing. It ends with an error if `jq` or `ccusage` is missing; you can still go on without them. `demo` writes the made-up sessions and ends with `20 made-up session files are in tmp/demo`. They tell of two invented projects, a bakery shop and a lighthouse log.

## Feature tour

Paste any block into a fresh shell in any directory. The blocks do not depend on each other. Each takes a second or two, but for the last. Steps 1 to 13 read only `tmp/demo`, and none reads your own sessions. Where a block starts with `demo`, that line writes the made-up sessions again; the one line it prints is not in the pictures. The pictures are the files in `docs/walkthrough`. Most end with a note that 1 record could not be read. That is on purpose: one file has a line that was cut off, as after a crash.

### 1. The whole story on one page

Start here. The page says what goes wrong in most sessions, who refused what, how long the agents waited, and what it cannot tell. The other steps open up one part of it. Its last line is a command that works from the root of the repository only; step 2 has the same command for any directory.

```sh
make -C friction-miner demo
make -C friction-miner run ARGS="report --home tmp/demo --since 2026-12-07 --until 2026-12-20"
```

![The report page: nine groups of trouble, then counts, waiting, tokens and limits](docs/walkthrough/01-report.svg)

*`report` over the two made-up weeks, in a terminal 150 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** `make lint` is on top with 9 sessions and the cause `not found`. The second line says 18 main sessions, 2 subagents, 77 calls, 21 failed and 6 refused.

**Broken:** an empty page, a Python traceback, or other numbers than in the picture.

### 2. Open the evidence

Every group has an id. `show` lists each place behind it, with the session and the file and line. With `--text` it also prints what the session says there.

```sh
make -C friction-miner demo
make -C friction-miner run ARGS="show f9109648 --text --home tmp/demo --since 2026-12-07 --until 2026-12-20"
```

![Nine places where make lint failed, each with the error text](docs/walkthrough/02-show-text.svg)

*`show` with `--text`, in a terminal 110 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** nine places, seven from Claude Code and two from Copilot, and all say `eslint: command not found`. So one missing tool explains the top row.

**Broken:** a place whose text has nothing to do with the group, or a count other than the 9 on the page.

### 3. What you had to correct

The tool notices when your next message says that the agent got it wrong. The last command shows the words.

```sh
make -C friction-miner demo
make -C friction-miner run ARGS="groups --signal corrected --home tmp/demo --since 2026-12-07 --until 2026-12-20"
make -C friction-miner run ARGS="show 65fcd4b4 --text --home tmp/demo --since 2026-12-07 --until 2026-12-20"
```

![Three groups with corrections](docs/walkthrough/03-corrected.svg)

*The command `groups`, in a terminal 132 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

![The same correction about prices.js in two sessions](docs/walkthrough/04-corrected-text.svg)

*The command `show`, in a terminal 110 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** three groups. `bakery/src/prices.js` is corrected in two sessions with the same sentence. That is a line for a rules file.

**Broken:** "Please work on the next item" counts as a correction, or `prices.js` is missing.

### 4. Did it get better?

Say you install the linter between the two weeks. `compare` counts in how many of 100 main sessions a group shows, before and after, so a busy week does not look worse than a quiet one.

```sh
make -C friction-miner demo
make -C friction-miner run ARGS="compare --home tmp/demo --before 2026-12-07..2026-12-13 --after 2026-12-14..2026-12-20"
```

![Thirteen groups with their rate before and after](docs/walkthrough/05-compare.svg)

*`compare` of the first week with the second, in a terminal 110 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** `make lint` falls from 80.00 to 12.50 and stands first. The two lines on top say 10 and 8 main sessions. The one failure that is left in the second week is planted.

**Broken:** `make lint` is not first, or `change` is not `after` minus `before`.

### 5. Stuck in a row

A streak is three or more failures of one tool in one session with no success of that tool between. The tool is `Bash` or `Edit`, not the command, and the streak is listed under its first failed command.

```sh
make -C friction-miner demo
make -C friction-miner run ARGS="groups --signal streak --home tmp/demo --since 2026-12-07 --until 2026-12-20"
```

![One group, npm test, with a streak](docs/walkthrough/07-streak.svg)

*`groups` with one signal, in a terminal 132 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** one group, `npm test`, with `failed 3, masked 2, streak 1`. Masked means that the output shows a failure but the call is not marked as failed. Here `npm test | tail` hides it.

**Broken:** no row, or a streak for `pytest`, which fails only once in each session.

### 6. What the agents wait for

Hours of sleeps, polling loops and questions to you.

```sh
make -C friction-miner demo
make -C friction-miner run ARGS="waiting --home tmp/demo --since 2026-12-07 --until 2026-12-20"
```

![Hours of waiting by agent and kind](docs/walkthrough/06-waiting.svg)

*`waiting`, in a terminal 90 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** Claude Code has 0.50 hours of `sleep`. Two subagents sleep for the same 20 minutes, and that counts once. `all` is less than the sum of its parts when kinds overlap, and `owner` is never in it.

**Broken:** 0.83 hours of `sleep`, which would count the two subagents twice.

### 7. Who says no

A refused call did not run. This shows whether a rule, the classifier or you refused it.

```sh
make -C friction-miner demo
make -C friction-miner run ARGS="refusals --home tmp/demo --since 2026-12-07 --until 2026-12-20"
```

![Six refusals by rule, classifier and owner](docs/walkthrough/08-refusals.svg)

*`refusals`, in a terminal 90 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** 6 in total: 3 by the owner, 2 by a rule and 1 by the classifier. The row of Copilot has `-` as the tool, since Copilot does not write down which one it was.

**Broken:** a refusal is counted as a failure, so the total is below 6.

### 8. How calls end

All calls by tool, project and week, and how each one ended.

```sh
make -C friction-miner demo
make -C friction-miner run ARGS="calls --home tmp/demo --since 2026-12-07 --until 2026-12-20"
```

![Calls by agent, project, tool and week](docs/walkthrough/09-calls.svg)

*`calls`, in a terminal 120 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** 77 calls, 51 ok, 21 failed, 5 refused. The report says 6 refused because the refusal of Copilot names no call.

**Broken:** the columns of a row do not add up to `calls`.

### 9. Which sessions there are

Each session with its project and time. A subagent names its parent.

```sh
make -C friction-miner demo
make -C friction-miner run ARGS="sessions --home tmp/demo --since 2026-12-07 --until 2026-12-20"
```

![Twenty sessions of three agents](docs/walkthrough/10-sessions.svg)

*`sessions`, in the time zone UTC, in a terminal 100 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** 20 rows. `oven` and `dough` have `c90bake` as parent. The clock times follow your time zone, so they can differ from the picture by some hours. Far from Europe and America the days in other steps can shift too.

**Broken:** an agent is missing, or a subagent has no parent.

### 10. Tokens, against another program

The command `tokens` is ours. The one after it is ccusage, a separate program, on the same files. It gets no network, and it reads only the made-up folder.

```sh
make -C friction-miner demo
make -C friction-miner run ARGS="tokens --agent claude --home tmp/demo --since 2026-12-07 --until 2026-12-20"
CLAUDE_CONFIG_DIR=tmp/demo/.claude /usr/bin/sandbox-exec -f friction.sb ~/.local/bin/ccusage claude daily --offline --since 20261207 --until 20261220
```

![Tokens by day as friction counts them](docs/walkthrough/11-tokens.svg)

*The command `tokens`, in a terminal 90 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

![Tokens by day as ccusage counts them](docs/walkthrough/12-ccusage.svg)

*ccusage, in a terminal 120 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** every day is equal in both. The totals are 2,360 input, 15,340 output, 53,100 written to the cache and 1,239,000 read from it.

**Broken:** one number differs.

### 11. Narrow it down

Every command but `compare` takes a period. All take `--agent` and `--project`.

```sh
make -C friction-miner demo
make -C friction-miner run ARGS="groups --agent codex --project lighthouse --home tmp/demo --since 2026-12-07 --until 2026-12-20"
```

![Two groups of Codex in the lighthouse project](docs/walkthrough/13-narrow.svg)

*`groups` for one agent and one project, in a terminal 132 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** two groups: `pytest` in 3 sessions and `git push` in 1.

**Broken:** `make lint` shows up. It never runs in Codex here.

### 12. JSON for your own scripts

Every command takes `--json`.

```sh
make -C friction-miner demo
make -C friction-miner run ARGS="groups --json --home tmp/demo --since 2026-12-07 --until 2026-12-20" | /usr/bin/jq -c '.rows[] | [.id, .target, .sessions]'
```

![One short JSON line for each group](docs/walkthrough/14-json.svg)

*`groups --json` through jq, in a terminal 100 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** 13 lines, and the first is `["f9109648","make lint",9]`. The ids are the same as on the page.

**Broken:** jq says that it cannot parse the input.

### 13. Secrets stay out

One made-up `curl` command holds a token and a password. Only `show --text` may print text of a session. The first `grep` proves that the secret is in the session file.

```sh
make -C friction-miner demo
/usr/bin/grep -c made-up- tmp/demo/.claude/projects/-work-bakery/c40bake.jsonl
make -C friction-miner run ARGS="show a0d32ee8 --home tmp/demo --since 2026-12-07 --until 2026-12-20"
make -C friction-miner run ARGS="report --json --home tmp/demo --since 2026-12-07 --until 2026-12-20" | /usr/bin/grep -c made-up-
```

![The number 1, two places without text, then the number 0](docs/walkthrough/15-secret.svg)

*The three commands after `demo`, in a terminal 110 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** `1`, then the two places without any text, and then `0`: neither the token nor the password is in the report. The block ends with exit code 1, which is how `grep` says that it found nothing.

**Broken:** the last number is above 0.

### 14. Nothing can leave or be written

`make run` starts the program inside a sandbox of macOS. Here two other programs try to break out of the same sandbox. The last command is the control: the same `curl` without the sandbox.

```sh
/bin/mkdir -p tmp
/usr/bin/sandbox-exec -f friction.sb /usr/bin/touch tmp/leak
/usr/bin/sandbox-exec -f friction.sb /usr/bin/curl -sS https://example.com
/usr/bin/curl -sS -o tmp/page -w '%{http_code}\n' https://example.com
```

![Two programs are refused in the sandbox, and the control gets 200](docs/walkthrough/16-sandbox.svg)

*The three commands after `mkdir`, in a terminal 110 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** `Operation not permitted`, then `Could not resolve host`, and then `200` for the control.

**Broken:** the file `tmp/leak` exists, or a web page appears. If the control fails too, you are offline and the line before it proves nothing.

### 15. The checks

All checks run on made-up and published sessions. They take about half a minute.

```sh
make -C friction-miner test
```

![85 of 85 checks passed](docs/walkthrough/17-test.svg)

*The command `test`, in a terminal 110 columns wide. A rendering of the program's real output, not a photograph of a window. The shader of ph is not in it.*

**Right:** `85 of 85 checks passed`. The second line says where the expected answers come from: 23 of them from outside this project.

**Broken:** any other number of passed checks. On a busy machine run it once more before you believe a timeout.

## Try it on your own things

Run this in a shell of your own, not through an agent:

```sh
make -C friction-miner run ARGS="report"
```

It reads `~/.claude/projects`, `~/.copilot/session-state`, `~/.codex/sessions` and `~/.codex/archived_sessions` for the last 14 days. It took 25 to 37 seconds on two busy weeks. It writes nothing, so there is nothing to undo. The page shows real names of projects, commands and files, so look before you share it. The command on its last line works from the root of the repository only.

Then open the evidence of the group whose commands fail in most sessions. The inner command finds its id. For another group, put its id from the page in place of `$(...)`.

```sh
make -C friction-miner run ARGS="show $(make -C friction-miner run ARGS='groups --signal failed --json' | /usr/bin/jq -r '.rows[0].id') --text"
```

This prints text of your sessions to the terminal. If an agent runs it for you, its model sees that text. 

After you fix something, compare a week before with a week after:

```sh
make -C friction-miner run ARGS="compare --before 2026-12-10..2026-12-16 --after 2026-12-17..2026-12-23"
```

The command below compares the counts on your sessions with ccusage and `jq`. It prints only the names of the comparisons and equal or not, and takes 10 to 13 minutes.

```sh
make -C friction-miner check-live
```

`friction` has run on the sessions of this one Mac only, and only for counts. It has never been tried on another person's sessions, on Linux or Windows, or on months of sessions at once. Nobody has yet read the groups of real sessions and said whether they help.

## What is not there

- **It does not say why.** A cause such as `not found` is a symptom. On two answer keys that no builder had seen, it finds 6 of 16 planted problems. Tools that let a model read the text find 11 to 16.
- **It proposes no fix.** You read the evidence and decide.
- **Corrections and stops are upper bounds.** Another program or agent can cause them. The words it looks for are English only.
- **Masked failures can be false alarms.** How often is not measured.
- **Tokens of a group are an estimate.** The tokens of an answer are split equally over its calls. The totals by day are exact.
- **Codex marks its commands and failed scripts only.** Its other calls count as `unmarked`. Copilot does not say which call was refused.
- **Some sleeps are missed.** A sleep inside a script of Claude Code's `REPL` tool is not seen.
- **There is no screen to click through, and no colour.** It prints plain text.

Only you can judge whether the top groups are worth fixing, whether the corrections it finds are real ones, and whether a model may read message text in a version 2. That last question is open in [docs/DECISIONS.md](docs/DECISIONS.md).

## If something looks wrong

Run the checks. They are in `tests`:

```sh
make -C friction-miner test
```

`holdout` has 37 more, written by someone who did not build the features:

```sh
make -C friction-miner holdout
```

Read `.github/adrs/001-friction-miner/adrs/ADR-001-read-judge-print.md` first. It has the exact rule for each count. If a number is off, start with `make -C friction-miner run ARGS="show ID"`, open the file at the line it names (the path starts below your home folder, or below `tmp/demo` in the tour), and compare it with the rule in `src/friction/rules.py`. If a session is missing or read wrongly, look at the reader of that agent in `src/friction/read`.

All pictures but the diagram come from `docs/walkthrough/render.py`. After a change, this makes them again. It also runs the checks once, for the last picture:

```sh
make -C friction-miner demo
~/.pyenv/shims/python3 docs/walkthrough/render.py
```
