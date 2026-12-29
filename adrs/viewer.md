# Viewer

Scope: `viewer/src/`, `viewer/readers/`, `viewer/Cargo.toml`

`sessions` is one Rust program. Without a command it is a viewer in a terminal pane: a list with search, a session to read, insights and usage. With `find`, `show`, `usage` or `index` it answers on the command line, as text, Markdown or JSON. It is a program and no model, and it never changes a session file.

## One program for people and for agents

`viewer/src/main.rs` reads the options and starts either the screens in `viewer/src/view.rs` or a command. Both ask the same questions of the index through `viewer/src/ask.rs`, so a number on the screen and in the JSON has one source. There is no library, no server and no background process: each start reads what is new, answers and ends.

Why: an agent can use what a person sees, and nothing has to be kept running.

## The readers are a crate of their own

`viewer/readers/` is the crate `agent-data-readers`. It turns a session file of an agent into what was said, the calls with their results and the tokens, in one pass. It is a copy from agent_data_duckdb, where the DuckDB extension is built on the same code, and `viewer/readers/README.md` names the commit. It is changed there and copied again.

Why: the agents change their formats often, and one reader is mended once.

## The index is one SQLite file with full-text search

`viewer/src/index.rs` keeps every session, call and answer in one SQLite file, with a full-text index over what was said, run, written into files and printed. Several viewers can read while one writes. The file can be deleted at any time and is made again from the session files. `SCHEMA` in that file is its version: a change of it makes the index anew.

Why: search has to stay fast as the history grows, and two viewers must not block each other.

## All text can be searched, and no output is stored twice

Every word of every output is in the full-text index. The text of an output is not stored. A call knows the place of its result in the session file, and the reader takes it from there when a session is opened.

Why: keeping only the start and end of outputs lost the word that names the error in some failed calls on a real history, and storing all of it would double the disk space.

## The newest sessions are read first

On the first start the newest files are read first and can be used while the rest follows. After that only files that grew are read, and only their new records are added. While the viewer is open it looks again every few seconds.

Why: the first reading of a large history takes minutes.

## The program draws its own text cells

`viewer/src/cells.rs` writes lines of coloured pieces and only the lines that changed, inside one synchronized update. There is no terminal framework. Text from a session is cleaned of control codes before it is drawn, and no line is wider than the pane.

Why: a key has to be answered at once on a large history, and a session file must not be able to steer the terminal.

## It reads the usual folders, or the ones that are named

It reads `~/.claude`, `~/.codex` and `~/.copilot`, and what `CLAUDE_CONFIG_DIR` and `CODEX_HOME` say. `--home`, `--claude`, `--codex`, `--copilot` and `--index` name other places, which is how the checks and the guide keep made-up sessions apart from real ones.

## It opens no connection and writes only its index

The index holds all that was said in all sessions, so it lives outside every repository, in `~/Library/Caches/agent-sessions`, readable by its owner only. A check asks macOS that no connection is opened and nothing else is written.

## ph is asked, and is not needed

`viewer/src/ph.rs` asks the terminal multiplexer ph which sessions are live in a pane and which wait for a person, and sends the person there. In a popup of ph the viewer ends then, since the popup stands before every pane. ph opens no session of Copilot, so there the viewer says the command. `--no-ph` and any terminal without ph leave that out, and ctrl-o then says the command to go on with a session.

## Prices are a table in the code

`viewer/src/prices.rs` holds list prices for a million tokens with the date they were read. A model that is not there shows "no price". What is shown is what the tokens would cost at these prices, not a bill.
