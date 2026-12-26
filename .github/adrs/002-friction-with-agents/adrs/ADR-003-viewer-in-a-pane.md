# ADR-003: a viewer in a terminal pane, in Rust

Status: decided, 2026-12-25. The owner chose the pane, text cells and a command that later becomes a ph plugin, and left the language and the soundness to this run.

`sessions` is one program that shows the sessions of all agents in a terminal pane: a list with search, a reader, usage and insights. The same program answers on the command line with JSON, for agents and scripts.

**Rust.** The terminal is the only interface, so there is no web page or notebook for Python to serve.

- One file to install. Python needs an interpreter and the DuckDB package beside it, and neither is on this Mac by itself.
- The readers of `agent_data` are Rust. Linked in, they hand over what they read, with no second program between.
- ph and its viewer `ph-view` are Rust, so a plugin of it is a folder with one program.
- It builds here from crates that are already on this Mac.

**Text cells, drawn by the program itself.** It writes only lines that changed, in ph's colours, inside one synchronized update. No framework. The checks hold it to this: the middle one of many keys is answered within 50 ms, no line is wider than the pane at any size, and text from a session can't send control codes to the terminal.

On the owner's whole history (tens of thousands of files, tens of GB) a key takes 4 to 8 ms in the list and 13 ms in a long session, a search 4 to 67 ms, the insights 0.2 s, and the first list 1 s. The very first screen after the Mac forgot the file takes up to 5 s. The program needs about 150 MB.

**A command, then a plugin.** `sessions` runs in any pane. With `ph popup sessions` it floats. It asks ph who is live (`ph ls --json`) and sends you there (`ph focus`, `ph open`). When ph has plugins it becomes one.

**Version 1 stays as the second opinion.** `friction` is frozen and no product any more. The checks run it on the same sessions and compare counts, since it was written apart from the new readers.
