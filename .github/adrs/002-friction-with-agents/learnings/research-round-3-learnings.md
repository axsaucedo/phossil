# Learnings of the third round

- 2026-12-25. ph's own index covers thousands of transcripts, more than my archive. It leaves out what tools printed and helper sessions on purpose, because nobody looks for a session by them.
- 2026-12-25. The desk search in two rounds never named the owner's own extension, `agent_data` for DuckDB, which reads the same files. Look in his own repositories first.
- 2026-12-25. `agent_data` drops the output of tools for Claude Code, takes only the first call of a message, turns messages typed while the agent works into parse errors, and reads every file again for each query, also to open one session.
- 2026-12-25. The extension can be built and tested with no download: it uses a small part of the `duckdb` crate, and 200 lines on DuckDB's own C header stand in for it. All its tests pass on that build.
- 2026-12-25. Reading is not the slow part. The extension with `read_calls` reads 6.2 GB in 1.8 s in parallel. AgentsView needs 189 s for the same files, mostly for its index of all the text.
- 2026-12-25. With the start and the end of each output, 1,500 characters each, the index is 120 MB instead of 2.9 GB, and a search in it 0.25 s instead of 1.8 s. What stands in the middle of a long output is not found.
- 2026-12-25. AgentsView counts none of 306 Codex failures in the large archive, now that its records are complete. The first count in round 2 was right about the kind and too kind about the number.
- 2026-12-25. DuckDB lets one process write a file, and no other process may open it meanwhile. Two viewers on one index do not work without a further step. SQLite has no such limit.
- 2026-12-25. ph says the session id of each pane (`ph ls --json`), so a past session and a live pane are tied by one comparison. A fake agent needs only the name `claude` and a session file for its process.
- 2026-12-25. A picture of a terminal made by cutting the byte stream at any place breaks characters. The driver first blamed the viewer for a shifted row that was its own fault.
- 2026-12-25. Made-up sessions hide what real files hold. Bare counts by agent on the real ones showed at once that calls were counted twice, from records that repeat what was sent to the model. Count on real files early, without reading text.
- 2026-12-25. A failing test looked like a stale number and was a leak: records that name no folder slipped through after a session went to a folder off the list. Ask why a number changed before changing it.
- 2026-12-25. agent_data is a public repository. A commit there must not hold numbers from the owner's own files. One did for a minute, was never pushed, and is reworded.
