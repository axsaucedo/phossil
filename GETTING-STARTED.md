# Getting started with sessions and the friction skill

> **Read by a fresh agent** that had only this guide and got through from top to bottom on 26 December 2026, 07:35. It could not try what needs your real sessions, your ph, an install, a push or the mouse: the signs of live sessions, the jump with ctrl-o in ph, the skill on a project of yours, and the numbers about your own history. What stands there comes from the builder.

## 1. What it is

`sessions` is a viewer in a terminal pane for everything that you and your coding agents (Claude Code, Codex, Copilot) did on this Mac. You type a word and see at once every session where it was said, run or printed, read any of them, and see what fails, what waits for you and what the tokens would cost. The friction skill is its companion: an agent reads the sessions of one project and tells you what keeps costing time, why, and the exact change that would stop it.

![Sixteen made-up sessions in the viewer](docs/pictures/list.png)

Two words come up often. *ph* is your terminal multiplexer for agents, [agentic-multiplexer](https://github.com/axsaucedo/agentic-multiplexer), and the viewer works without it too. *The builder* is the agent that made this. Under each feature stands who tried it: the builder, or a fresh agent that had only this guide.

All pictures and outputs here come from the real program on made-up sessions about a bakery, a lighthouse and an orchard. Section 3 makes the same ones for you.

## 2. How it fits together

```
  what the agents write                 the viewer                        what you use
 ┌──────────────────────┐        ┌───────────────────────┐        ┌──────────────────────────┐
 │ ~/.claude            │ reads  │ sessions              │ draws  │ list, reader, insights,  │
 │ ~/.codex             ├───────▶│ one program, no model ├───────▶│ usage                    │
 │ ~/.copilot           │ only   │ no connection         │        ├──────────────────────────┤
 └──────────┬───────────┘        └───┬───────────────▲───┘        │ find, show, usage --json │
            │                        │ keeps         │ asks       │ for scripts and agents   │
            │                        ▼               │            └──────────────────────────┘
            │              ┌───────────────────┐ ┌───┴────────────────────┐
            │              │ index.db, private │ │ ph: which panes are    │
            │              │ all text you can  │ │ live, which one waits  │
            │              │ search            │ │ (only if you run in ph)│
            │              └───────────────────┘ └────────────────────────┘
            │ one project only
            ▼
 ┌──────────────────────┐        ┌───────────────────────┐        ┌──────────────────────────┐
 │ the friction skill   │ short  │ your agent, a model   │ writes │ report.md: what, why,    │
 │ shorten.py           ├───────▶│ reads them and the    ├───────▶│ and one exact change     │
 │                      │ texts  │ project               │        │ for each                 │
 └──────────────────────┘        └───────────────────────┘        └──────────────────────────┘
```

The index is a database file that makes the search fast. Deleting it loses nothing, it is made again. The skill does not use the viewer: they only read the same files.

## 3. Get started

You need `make` and Rust (`cargo`), which are on this Mac. Nothing here touches your own sessions.

**Make the sessions and open the viewer.** The first time, the second command builds the program before anything is drawn, about one minute. After that it opens at once.

```sh
make -C friction-miner try-demo
make -C friction-miner try
```

The first command says `16 made-up sessions, 2 helpers and the project bakery are in tmp/guide`. The second fills the terminal with the picture above. At the left are the sessions, newest first, each with its project, the number of calls (what the agent ran or opened), the failed ones in red, and its age. The sign says which agent: `◆` Claude Code, `▣` Codex, `»` Copilot. At the right is the session you are on, if the terminal has 100 columns or more. **F1 explains every key and sign**, and Escape closes it.

**Search.** Type `eslint`. Five sessions stay. `1×` or `2×` says how often the word is in each, and the right side shows the place:

![The search for eslint](docs/pictures/search.png)

**Read.** Press Enter. The session opens at that place. Long rows of calls are folded into one line, short ones and the one with your word are open:

![Reading a session](docs/pictures/read.png)

Escape goes back to the list, a second Escape clears the search, and Escape with nothing typed ends the viewer. So does ctrl-c, anywhere.

**Then open your own.** Your index exists already, made on 25 December, so only what is new since then is read. Should you ever delete it, the next start reads everything again: the newest sessions are there after a few seconds, the rest took 5 to 17 minutes for tens of GB. The index takes about 4 GB.

```sh
make -C friction-miner sessions
```

## 4. Features, one by one

Each part starts in the list of the made-up sessions with nothing typed. Press Escape until the search is empty, or open the viewer again with `make -C friction-miner try`. The same keys work on your own sessions.

### See which agents wait for you

If you open the viewer in a pane of ph, sessions that are live there carry a sign, and those that wait for you stand on top with their question.

![One session waits, one works](docs/pictures/live.png)

ph is not asked in the made-up try-out, so look at this one on your own sessions with `make -C friction-miner sessions` in a ph pane. The signs: `●` waits for you, `◐` works, `✓` is done and you have not looked yet, `✕` ended with an error.

*Verified: run by the builder in a separate ph with a stand-in for Claude Code, 2026-12-26. Nobody has seen it with your own panes.*

### Go to a session, or on with an old one

Press ctrl-o on any session. In ph it takes you to its pane, or opens a new tab that goes on with it. Outside ph it writes the command at the bottom, for you to copy, in two lines that can be pasted together. Escape puts it away. To mark text with the mouse, hold the key with which your terminal keeps the mouse for itself: Option in iTerm2, Shift in many others.

```
cd 'tmp/guide/bakery' &&
claude --resume 6513270e-269e-4d37-b2a7-4de452e6b438
```

Do not run this one: the session is made up and Claude Code does not know it.

*Verified: the message, run by a fresh agent on 2026-12-26. The jump in ph, by the builder in a separate ph, 2026-12-26.*

### Search everything, and narrow it

Words find what you said, what the agent said, what it ran, what it wrote into files and what was printed. Add filters to them, or use filters alone.

| Type | Sessions that stay |
|---|---|
| `make lint` | with both words, anywhere |
| `"no module named"` | with these words one after the other |
| `p:bakery` | of this project |
| `a:codex` | of this agent: claude, codex or copilot |
| `d:7` | of the last 7 days. Also `d:12h` and `d:2w` |
| `is:failed` | where a call failed. With words: where the call with these words failed |

Try `tides is:failed`. Two sessions stay, one of Codex and one of Copilot: the same missing module in two different agents.

*Verified: run by a fresh agent on 2026-12-26.*

### Read a session quickly

In an open session these keys jump to what matters:

| Key | Goes to |
|---|---|
| `n` and `p` | your next message, the one before |
| `f` and `F` | the next failure, the one before |
| `/` and a word, then Enter | the next place with that word in this session. Escape ends the finding, before that the other keys only type |
| `g` and `G` | the beginning, the end |
| Enter | opens or closes the line you are on: a group, a call, what it printed |

Try it: type `"12.5 cents"`, with the quotes, press Enter, then `f`. You stand on `npm test`, and under it is `expected 1250 but got 12.5`.

*Verified: run by a fresh agent on 2026-12-26.*

### See what helpers did

A helper is a second agent that a session starts for a part of the work, also called a subagent. Type `midnight` and press the right arrow. The two helpers come out below the session, and each opens like any other. What an agent wrote to its helper stands there under "a program" and not under "you". The left arrow hides them.

![Two helpers below their session](docs/pictures/helpers.png)

*Verified: run by a fresh agent on 2026-12-26.*

### Insights: what fails, what waits, when you work

Press Tab in the list. The arrows left and right change the time range, and filters such as `p:bakery` count here too. The part "what fails most" is the short way to a cause: `make lint` is there for all three agents, so it is the project and not one agent. "Refused" is what you or a rule did not allow, "waited" is time in which the agent waited for you, a helper or a loop.

![Insights](docs/pictures/insights.png)

*Verified: run by a fresh agent on 2026-12-26.*

### Usage: tokens and what they would cost

Press Tab once more. "Written" and "cached" in the printed table are tokens written to and read from the cache of the provider. Reading there costs much less than new input, writing a little more. The dollars are what the tokens would cost at the public prices of the makers on 25 December 2026. If you pay for a plan, your bill is something else.

![Usage](docs/pictures/usage.png)

*Verified: run by a fresh agent on 2026-12-26. On your real sessions the tokens of 14 days are within 0.005% of `ccusage`, a common counter of tokens, reported by the builder.*

### Stars, and sessions without a person

ctrl-s puts a star on the session you are on, or takes it away. Type `is:starred` to see only those. The list leaves out runs that a script started and nobody sat at. ctrl-r shows them too, with the helpers, and hides them again. There is no such run among the made-up sessions, so here you only see the helpers come.

*Verified: run by a fresh agent on 2026-12-26.*

### Watch a session that is still going

An open session grows as its agent works. Press Enter on the top row, the invoice, then `G` for its end. Then run this in a second terminal and look at the first:

```sh
make -C friction-miner try-more
```

Within about two seconds a new call and the sentence `The invoice has all five pages now.` appear. This changed the numbers a little, so make the sessions anew before you go on: `make -C friction-miner try-demo`.

*Verified: run by a fresh agent on 2026-12-26.*

### Without the viewer, for scripts and agents

The same questions work as plain commands. In the try-out they go into `ARGS`, and `make` first prints a line that starts with `Finished`:

```sh
make -C friction-miner try ARGS="find tides is:failed"
```

```
353c631c-dfd4-4f37-9200-339d068739fa  codex   lighthouse          25 Dec 15:41
    add the winter tides to the log and check them against the almanac
    3× … ed with code 1 Output: ModuleNotFoundError: No module named 'tides'
5848fc64-296c-464d-adcf-975c9f395ef1  copilot lighthouse          20 Dec 16:11
    the fog horn page loads twice
    2× … ModuleNotFoundError: No module named 'tides'
2 sessions
```

`show` and the first letters of an id print a session as Markdown, and `usage` prints tokens and dollars:

```sh
make -C friction-miner try ARGS="show 5a24"
make -C friction-miner try ARGS="usage p:bakery"
```

The second one prints:

```
                                   input   written    cached    output  list price
all                                  63k      210k      4.6M       45k       $3.04

claude-opus-5-6                    1,176      148k      3.1M       26k       $1.90
gpt-6-2-astra                        56k         0      148k     5,591       $0.73
claude-sonnet-5-6                    443       62k      1.2M       13k       $0.40
gpt-6-luna                         5,400       600       36k       604       $0.00

bakery                               63k      210k      4.6M       45k       $3.04
```

With `--json` the answers are for programs:

```sh
make -C friction-miner try ARGS="find tides --json --limit 1"
```

On your own sessions, call the program itself:

```sh
viewer/target/release/sessions find "make lint"
```

*Verified: run by a fresh agent on 2026-12-26.*

### The friction skill: why does it keep going wrong?

The viewer counts and finds. To say why something goes wrong, somebody has to read, and that is work for a model. A skill is a page of instructions that an agent follows.

```
 you ask ──▶ shorten.py cuts     ──▶ the agent reads   ──▶ it opens the    ──▶ report.md, and
             each session of         every text, oldest    project to          the three costliest
             one project to          first                 confirm each        findings in the chat
             a short text                                  cause
```

This lets Claude Code do it on the made-up bakery. It starts Claude Code, takes one to two minutes, prints nothing until it is done, and counts towards the limits of your Claude plan.

```sh
make -C friction-miner try-friction
```

A model words it differently each time. This is from one run:

> **Agents edit `src/prices.js`, which is generated.** `make prices` overwrote a new price once, and once you had to stop the agent. The fix is a "do not edit" header from `scripts/prices.sh` and one line in `CLAUDE.md`.
>
> **The server is started in the foreground.** One session hung for 10 minutes.
>
> **`make lint` cannot run.** It failed in all 5 sessions that tried it, because ESLint is neither declared nor installed.

The whole report, with the places and the exact changes, is in `tmp/friction/report.md`. It changes nothing in the project. This command ends after its answer, so to have a change made, give the report to an agent in that project. In a session of your own you just answer.

For a project of your own, paste this into a session of Claude Code, Codex or Copilot, with your folder in it. The texts that it reads go to the provider of that agent's model, so for work projects use one that is allowed there.

```
Follow skills/friction/SKILL.md for the project /path/to/your/project and the last 14 days.
```

*Verified: run by a fresh agent on 2026-12-26. On a made-up test set with 16 known causes it found all 16, reported by the builder. Nobody has run it on your real sessions.*

## 5. Decisions made without you

*agent_data* below is your DuckDB extension that reads agent sessions, and *version 1* is `friction`, the first program of this project, which only counted. AgentsView is the viewer that you wanted this to match.

| Question | Chosen | The alternative | How to undo |
|---|---|---|---|
| Which language | Rust, reading the files with the code of agent_data | Python: less code, but slower with tens of GB | a rewrite. The [decision record](.github/adrs/002-friction-with-agents/adrs/) says when that would pay |
| Which database for the index | SQLite with its text search | agent_data, which is for questions in SQL and too slow for each key | one file, `viewer/src/index.rs` |
| Which sessions it reads | all in the usual folders, work included, as you said there is no restriction | a list of allowed projects | name folders with `--claude`, `--codex`, `--copilot` and an own `--index` |
| A copy of all text on the disk | yes, in one file that only you can read. What calls printed is not copied, only made searchable | no index, and a search of minutes | delete `~/Library/Caches/agent-sessions` |
| Command or ph plugin | a command, which also works outside ph | a plugin | nothing to undo, a plugin can call it |
| Dollars | public list prices, written into the program | no dollars, only tokens | `viewer/src/prices.rs` |
| Other agents (Cursor, Gemini, Grok) | left out | more readers | add a reader |
| Version 1, `friction` | kept but not worked on: the checks compare the counts of the viewer with it | delete it | delete `src/` and the checks that use it |

**These wait for you.** Answer in the pane of this project, friction-miner. A yes or no for each is enough.

1. **Shall I put `sessions` into `~/.local/bin`?** Then the word `sessions` is enough in any shell, and `ph popup sessions` lays it over what you do. I recommend yes. You can also do it: `make -C friction-miner install`.
2. **Shall I link the friction skill for all your agents?** Then "what keeps going wrong in this project?" starts it. I recommend yes, after you have read one report. It is two links, in `~/.claude/skills` and `~/.agents/skills`.
3. **Shall I push the branch `viewer-reads` of agent_data?** It holds the reading code that the viewer is built from, and it is only on this Mac. The repository is public. I recommend yes to the branch, and a pull request later.
4. **May `cargo update --workspace` run once in agent_data?** It writes down the exact versions of what the DuckDB extension is built from, now that its reading code is a part of its own. It may download. I recommend yes, before a pull request.

## 6. Known limits, and what nobody verified

- The first reading of all sessions is slow, 5 to 17 minutes, and its index takes about 4 GB.
- If the Mac has not used the files for a while, the first list can take up to 5 seconds. Then it is about 1 second, and keys answer in 4 to 15 ms.
- A folder that can't be read is passed over in silence.
- Codex changed its format over time. A session that mixes the old and the new one may show a call twice or not at all.
- One model can stand under two spellings, `gpt-6.2-astra` in a session and `gpt-6-2-astra` in usage.
- `cafe` finds `café`, but does not highlight it.
- Models without a public price show "no price" and are missing in the sum.
- Copying text with the mouse needs the key that your terminal uses to pass the mouse by, because the viewer takes clicks.
- Nobody tried it over ssh, on Linux, or on a full disk.
- Nobody but the builder has seen it on your sessions, and that only as counts and times. How it feels in your day is for you to find.

## 7. Where to read more

- [README.md](README.md): all keys and commands on one page.
- [skills/friction/SKILL.md](skills/friction/SKILL.md): what the skill tells the agent.
- [REPORT.md](.github/adrs/002-friction-with-agents/REPORT.md): each feature of AgentsView, and whether it is here.
- [The decisions](.github/adrs/002-friction-with-agents/adrs/): why it is built this way.
- [viewer/src](viewer/src) and [viewer/checks/check.py](viewer/checks/check.py): the program, and the 34 checks that drive it.
- [docs/friction.md](docs/friction.md) and [WALKTHROUGH.md](WALKTHROUGH.md): version 1, which only counts.

To remove the try-out: `rm -r tmp/guide tmp/friction`.
