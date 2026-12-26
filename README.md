# sessions

What you and your coding agents did, in a terminal pane. `sessions` reads the files that Claude Code, Codex and Copilot write on your Mac. You search in all that was said, run and printed, read any session folded, and see when you work, what fails, what waits and what the tokens would cost.

New here? [GETTING-STARTED.md](GETTING-STARTED.md) tells the idea, the interface, how it is checked and what is open.

```sh
make build        # once. It needs Rust
make sessions     # the viewer, in this terminal
make install      # puts it into ~/.local/bin, so that "sessions" is enough
```

![A search over made-up sessions](docs/pictures/search.png)

The first time it reads everything, the newest sessions first. They are there after a few seconds, and you can work while the rest is read: 5 to 17 minutes for tens of GB of sessions. After that it only reads what is new.

## The viewer

| Key | What it does |
|---|---|
| any words | sessions that have all of them, while you type: in what was said, run, written into files and printed. `"two words"` have to stand together |
| `p:shop a:codex d:7` | only this project, this agent, the last 7 days. Also `is:starred`, `is:live`, `is:failed`, `is:helper`, `is:all` |
| enter | reads the session, at the place that was found |
| `n` `p`, `f` `F`, `/` | in a session: your next message, the next failure, find |
| tab | insights, then usage, then back |
| → ← | the helpers of a session. On the other screens the time |
| ctrl-o | in [ph](https://github.com/axsaucedo/agentic-multiplexer): to the pane where the session is live, or on with it in a new tab. Elsewhere it says the command |
| ctrl-s, ctrl-r | a star, and runs that no person sat at |
| F1 or ? | help. Escape goes back, ctrl-c ends |

In ph, sessions that wait for you stand on top with their question. `ph popup sessions` opens it over what you do.

## Without the viewer

```sh
sessions find '"no module named" p:shop' --json     # for scripts and agents
sessions show 68dc369c --output > session.md        # a session as Markdown, with all that was printed
sessions usage d:7                                  # tokens by model and project, at list prices
```

`sessions --help` lists the rest, also how to read other folders than the usual ones.

## What it keeps, and where

It is a program on your Mac and no model. It opens no connection, and it only reads the files of the agents.

Its index is `~/Library/Caches/agent-sessions/index.db`, readable by you only. **It holds all that was said in all your sessions, those of your private folders too.** Delete the folder at any time, and it is made again:

```sh
rm -r ~/Library/Caches/agent-sessions
```

Your stars are in `~/.config/agent-sessions/stars`.

The prices are those on the makers' own pages on 25 December 2026, in `viewer/src/prices.rs`. A model that is not there shows "no price".

## Why does something keep going wrong?

That needs reading and not counting, so it is a skill for an agent: [skills/friction](skills/friction/SKILL.md). It reads the sessions of one project and writes a report with causes and exact changes. Link it once for each harness, and ask "what keeps going wrong in this project?":

```sh
ln -s "$PWD/skills/friction" ~/.claude/skills/friction     # Claude Code
ln -s "$PWD/skills/friction" ~/.agents/skills/friction     # Codex and Copilot
```

What the skill reads goes to the provider of the model that runs it.

## How it is made

`viewer/` is the program, in Rust. It reads session files with the crate `agent-data-readers` of [agent_data_duckdb](https://github.com/axsaucedo/agent_data_duckdb), the DuckDB extension for questions of your own in SQL. `make check-viewer` drives the real program on made-up sessions. The decisions are in `.github/adrs/002-friction-with-agents/adrs/`.

`src/` is version 1, which only counts: [docs/friction.md](docs/friction.md).
