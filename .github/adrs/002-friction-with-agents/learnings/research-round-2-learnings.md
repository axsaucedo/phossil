# Learnings of the second round

- 2026-12-25. AgentsView names all its colours as variables, and one layer of them is meant for a page around it. 20 lines of colours, put in by a page server of 40 lines, give it the purple neon. Its code is not copied.
- 2026-12-25. AgentsView sends telemetry unless `AGENTSVIEW_TELEMETRY_ENABLED=0` is set. All runs here set it, and the sandbox refuses the network anyway.
- 2026-12-25. Its "Generate" button for an insight starts an agent program that reads sessions. That is a model reading session text, so it needs his word before it is used on real ones.
- 2026-12-25. A search in all tool output for one or two letters can take 12 seconds in AgentsView, since its index knows pieces of three letters. From three letters on it takes 0.05 to 0.3 seconds. A search as you type has to wait for the third letter.
- 2026-12-25. ph already finds sessions by title and by what was typed, and resumes them (`ph find`, `ph open`). A pane program is only worth it for tool output and helper sessions.
- 2026-12-25. Version 1 reads all files anew for each command: a minute on 5.5 GB. It can count for a report, but it cannot be under a viewer.
- 2026-12-25. My own archive writes Codex records more simply than Codex does, so it says nothing about how a tool counts failures of Codex. Set 5 does.
