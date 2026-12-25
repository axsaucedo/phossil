# Proposed decisions, round 3

> **Decided by the owner's notes on 2026-12-25.** What holds now is in [ADR-003](ADR-003-viewer-in-a-pane.md), [ADR-004](ADR-004-agent-data-reads-sqlite-indexes.md) and [ADR-005](ADR-005-what-is-read.md).

Proposed on 2026-12-25, after [the findings](../research/round-3-findings.md). **Nothing here is decided.** They replace the decisions of rounds 1 and 2, which you did not approve. See it running first; the command is at the top of the findings.

Three ADRs, eight decisions. My recommendation is in bold.

## ADR-003: a viewer of our own, in a pane

**1. What is it built from?**

- **A: the spike, made solid.** Python, about 500 lines, with DuckDB as its only package. The heavy work is in your extension already.
- B: anew in Rust, as ph is. One program with nothing to install beside it, and better for others. Several times the work, before you know that you use it.
- C: your `examples/tui`, on Textual. It has the same three screens in mind. A framework draws it, so ph's neon and the speed are harder to get.

**2. How is it drawn?**

- **A: all in text cells, as ph's lists are.** It works today, and text stays text that you can select.
- B: also a time line of all sessions on engine-2d. Only once that engine is decided. The viewer would need three things from it: bars at any place, a click on one, and text that is cut to a width.

**3. How do you open it?**

- **A: a command now, and a ph plugin when ph has them.** The plugin work is still in research, and this is a good first one: a program in a pane that asks ph with `ph ls`, `ph focus` and `ph open`.
- B: wait for plugins.

**4. Two viewers at once?** DuckDB lets one program have the index.

- **A: one viewer. A second one takes you to the pane of the first.**
- B: SQLite in place of DuckDB. Any number of viewers, a first read four to six times as long, and two ways to read sessions to keep alive.

## ADR-004: your extension is the data layer

**5. What happens to the changes in `agent_data`?** They are on the branch `viewer-reads`, not pushed.

- **A: take all five commits.** You review, push and release them. Then `read_conversations()` gives rows in no fixed order and names unknown records by their kind, which others may notice.
- B: take only the new functions, `read_calls()` and `read_usage()`. Nothing changes for others. The viewer then reads conversations the slow way, and messages typed while the agent works stay parse errors.
- C: keep it to ourselves as a build of our own. No release, and it drifts apart.

**6. How much of a long output does the index keep?**

- **A: the first and last 1,500 characters.** Errors stand there. 0.12 GB for two weeks.
- B: all of it. Every word is found. 2.9 GB, and a search through all of it took 1 to 3 seconds.

## ADR-005: what may be read

**7. Which sessions does the viewer read?** It is a program on this Mac and no model. It keeps a copy of what was said in its index.

- **A: only the folders you list.** Your private folders stay out, and their text never enters the index. A new project is missing until you add it.
- B: all of them. Nothing is missing, and the text of your private folders is in the copy.

**8. What may the friction skill read?** This is about a model reading your text. It stays closed until you decide.

- **A: only the project you name, each time you ask.** That text goes to Anthropic when a Claude agent runs it. For your Codex and Copilot sessions that would be new.
- B: as A, but Claude Code sessions only.
- C: made-up sessions only.

## Not decided here

- **Version 1.** Nothing needs it now. I would leave it as it is and say so in its README. The plan will name it.
- The checks and the order of the work. They are in the plan, which I write after you decide.
