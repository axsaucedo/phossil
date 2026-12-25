# Learnings of the third round

- 2026-12-25. ph's own index covers thousands of transcripts, more than my archive. It leaves out what tools printed and helper sessions on purpose, because nobody looks for a session by them.
- 2026-12-25. The desk search in two rounds never named the owner's own extension, `agent_data` for DuckDB, which reads the same files. Look in his own repositories first.
- 2026-12-25. `agent_data` drops the output of tools for Claude Code, takes only the first call of a message, turns messages typed while the agent works into parse errors, and reads every file again for each query, also to open one session.
