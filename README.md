<h1 align="center"><img src="docs/banner.png" alt="phossil: what went wrong, again and again" width="820"></h1>

What you and your coding agents did, dug up in a terminal pane. `sessions` reads the files that Claude Code, Codex and Copilot write on your Mac: you search in all that was said, run and printed, read any session folded, and see when you work, what fails, what waits and what the tokens would cost. A skill beside it lets an agent read the sessions of one project and say what keeps going wrong, and why.

![A short film of the viewer on made-up sessions: a list of sessions of three agents, a search for eslint, a session read at the place that was found, then the insights and the usage.](docs/film.svg)

It is a program on your Mac and no model. It opens no connection, and it only reads the files of the agents.

## What you need

macOS, `make`, and [Rust](https://rustup.rs) 1.85 or later. It was built and tested with Rust 1.95 on macOS only. The made-up sessions and the checks need Python 3, and were run with 3.13. Some checks also need `jq` and [ccusage](https://github.com/ryoppippi/ccusage).

## Install

```sh
git clone https://github.com/axsaucedo/phossil
cd phossil
make build        # about a minute and a half, once
make install      # puts it into ~/.local/bin, so that "sessions" is enough
```

`~/.local/bin` has to be in your `PATH`. Without the install, `make sessions ARGS='usage d:7'` does the same as `sessions usage d:7`.

## The first minute

Try it on made-up sessions first. This writes 16 of them, about a bakery, a lighthouse and an orchard, into `tmp/guide`, and opens the viewer on those and not on yours:

```sh
make try-demo
make try
```

| Type | What happens |
|---|---|
| `eslint` | the five sessions in which that word was said, run or printed |
| Enter | the first of them, at the line where `make lint` failed |
| Escape, twice | back to the list, and to all sessions |
| Tab | the insights: calls a day, when you write, what fails most |
| Tab | the usage: dollars a day at list prices, by model and project |
| ctrl-c | ends |

The same program answers on the command line, for scripts and agents:

![A short film of five commands and what they print: the made-up sessions are written, a search finds where make lint failed, the same as JSON, all that one call printed, and the tokens by model and project.](docs/film-commands.svg)

```sh
make try ARGS='find "make lint" is:failed --limit 3'
make try ARGS='show cefe --call 9'
make try ARGS='usage d:7'
```

On your own sessions it is `make sessions`, or `sessions` after `make install`. The first time it reads everything, the newest sessions first. They are there after a few seconds, and you can work while the rest is read. After that it only reads what is new.

[GETTING-STARTED.md](GETTING-STARTED.md) tells the idea, the interface as data, and how to build on it.

## The viewer

| Key | What it does |
|---|---|
| any words | sessions that have all of them, while you type: in what was said, run, written into files and printed. `"two words"` have to stand together |
| `p:shop a:codex d:7` | only this project, this agent, the last 7 days. Also `is:starred`, `is:live`, `is:failed`, `is:helper`, `is:all` |
| Enter | reads the session, at the place that was found |
| `n` `p`, `f` `F`, `/` | in a session: your next message, the next failure, find |
| Tab | insights, then usage, then back |
| right and left arrow | the helpers of a session. On the other screens the time |
| ctrl-o | in [ph](https://github.com/axsaucedo/phactory): to the pane where the session is live, or on with it in a new tab, and a popup closes for that. Elsewhere, and for Copilot, it says the command |
| ctrl-s, ctrl-r | a star, and runs that no person sat at |
| F1 or ? | help. Escape goes back, ctrl-c ends |

In ph, sessions that wait for you stand on top with their question.

## Without the viewer

These read your own sessions. Put a project of yours in the place of `shop`, and an id that `find` printed in the place of `68dc369c`:

```sh
sessions find '"no module named" p:shop' --json     # for scripts and agents
sessions show 68dc369c --output > session.md        # a session as Markdown, with all that was printed
sessions usage d:7                                  # tokens by model and project, at list prices
```

`sessions --help` lists the rest, also how to read other folders than the usual ones.

## Why does something keep going wrong?

That needs reading and not counting, so it is a skill for an agent: [skills/friction](skills/friction/SKILL.md). It reads the sessions of one project, opens the project to confirm each cause, and writes a report with exact changes. Link it once for each harness, and ask "what keeps going wrong in this project?":

```sh
mkdir -p ~/.claude/skills ~/.agents/skills
ln -s "$PWD/skills/friction" ~/.claude/skills/friction     # Claude Code
ln -s "$PWD/skills/friction" ~/.agents/skills/friction     # Codex and Copilot
```

**What the skill reads goes to the provider of the model that runs it.** `make try-friction` lets Claude Code follow it on the made-up bakery. That takes a few minutes and counts towards your plan.

## What it keeps, and where

It reads the sessions in `~/.claude`, `~/.codex` and `~/.copilot`, and those of the Claude desktop app in `~/Library/Application Support/Claude`. `CLAUDE_CONFIG_DIR` and `CODEX_HOME` add a folder.

Its index is `~/Library/Caches/agent-sessions/index.db`, readable by you only. **It holds all that was said in all your sessions, those of your private folders too.** Delete the folder at any time, and it is made again:

```sh
rm -r ~/Library/Caches/agent-sessions
```

Your stars are in `~/.config/agent-sessions/stars`. The prices are the list prices on the makers' own pages on 25 December 2026, in `viewer/src/prices.rs`. A model that is not there shows "no price". If you pay for a plan, the dollars are not your bill.

## What works

- Search in everything that was said, run, written into files and printed, with filters for project, agent, days and outcome
- A session to read, with calls folded, failures marked, and all that a call printed
- The helpers of a session, also called subagents, under the session that started them
- Insights: calls a day, when you write, what fails most, what waits
- Usage: tokens and list prices by day, model, project and session
- `find`, `show` and `usage` as JSON or Markdown
- In ph: which sessions are live, which wait for you, and one key to go there
- The friction skill, and `friction`, an older program that counts failures, refusals and waiting by fixed rules: [docs/friction.md](docs/friction.md) and [WALKTHROUGH.md](WALKTHROUGH.md)

## What is missing on purpose

- **Other agents.** It knows Claude Code, Codex and Copilot. Sessions of Cursor, Gemini or others do not appear.
- **Other systems.** It was built and run on macOS only. Linux was not tried.
- **Search by meaning.** It searches words: "login broken" does not find "cannot sign in".
- **A model in the program.** No summaries and no grades of sessions. Saying why is left to the skill.
- **A server, a web page, a background process.** Each start reads what is new and answers.

**Take care:** the agents promise nobody to keep their formats. After an update of an agent, calls or tokens may be missing without a message. The first reading of a large history is long: 5 to 17 minutes for a large archive, with an index that can take a few GB. Few people have used it yet: please [open an issue](https://github.com/axsaucedo/phossil/issues) when something is missing or wrong.

## How it is checked

Every check starts a real program from outside, on made-up sessions, and says where its expected answer comes from. On 27 December 2026, on one loaded Mac, all of them passed:

| Command | Checks | Whose answer | Time |
|---|---|---|---|
| `make check-viewer` | 37 checks | 21 from somebody else: the session files read again by other code (13), another program run live (3), macOS (4), a published price example (1). 16 are our own rule | 2.5 minutes |
| `make test` | 87 of 87, for `friction` | 23 from somebody else: ccusage or `jq` (15), copied sets with answer keys (4), macOS (4). 64 are our own rule | 46 seconds |
| `make holdout` | 37 of 37, for `friction`, written apart from its code | 6 from somebody else, 31 our own rule | 48 seconds |
| `make test-readers` | 6 of 6, for the crate that reads the session files | made-up databases of Cursor, written by SQLite | seconds, once it is built |
| `make lint` | passes | the list in [FORBIDDEN.md](FORBIDDEN.md), ruff, and clippy with each warning as an error | a second, once the viewer is built |

```sh
make check-viewer   # needs Rust and Python 3; one check also runs ccusage, and one needs ph and clang and is skipped without them
make test           # needs Python 3, jq, ccusage and macOS sandbox-exec
make holdout
make test-all       # all of these but make lint, with one count at the end; make check runs both
```

What these numbers do not say:

- **Nothing runs the checks by itself.** They are run by hand.
- **The made-up sessions are ours.** If an agent changes its format tomorrow, all checks stay green and the viewer quietly shows less.
- **The checks of the viewer know a session and a text that must appear.** They catch what broke, not what nobody thought of. A tester who only tried to break it found 33 faults that 25 checks had missed. 29 are mended.
- **The skill has no check that runs again.** It was graded once, on 25 December 2026, on sessions with planted problems, by graders that did not know which tool wrote which report. It found 16 of 16 points, but on a set that turned out too easy: the same agent without the skill scored nearly as well.
- **`friction` finds what fails, rarely why.** On two answer keys that its builders had not seen it scores 6 and 6 of 16, level with a published scan without a model (5 and 6) and far below tools that let a model read (11 to 16).

[adrs/](adrs/README.md) has the architecture as it is now, with the reason for each decision.

## License

[Apache-2.0](LICENSE). phossil is not part of Claude Code, Codex or Copilot and is not endorsed by their makers. [NOTICE](NOTICE) says what comes from where: four sets of made-up sessions with answer keys from agent-friction, and the reader crate from agent_data_duckdb, both under the MIT licence.
