# Learnings of the second round

- 2026-12-25. AgentsView names all its colours as variables, and one layer of them is meant for a page around it. 20 lines of colours, put in by a page server of 40 lines, give it the purple neon. Its code is not copied.
- 2026-12-25. AgentsView's telemetry is off unless one opts in, says its configuration page for v0.53.0. An earlier version of this line said the opposite, from a guess. All runs here set `DO_NOT_TRACK=1`, and the sandbox refuses the network anyway. It looks for updates on its own unless `disable_update_check = true` is in its settings.
- 2026-12-25. Its "Generate" button for an insight starts an agent program that reads sessions. That is a model reading session text, so it needs his word before it is used on real ones.
- 2026-12-25. A search in all tool output for one or two letters can take 12 seconds in AgentsView, since its index knows pieces of three letters. From three letters on it takes 0.05 to 0.3 seconds. A search as you type has to wait for the third letter.
- 2026-12-25. ph already finds sessions by title and by what was typed, and resumes them (`ph find`, `ph open`). A pane program is only worth it for tool output and helper sessions.
- 2026-12-25. Version 1 reads all files anew for each command: a minute on 5.5 GB. It can count for a report, but it cannot be under a viewer.
- 2026-12-25. My own archive writes Codex records more simply than Codex does, so it says nothing about how a tool counts failures of Codex. Set 5 does.
- 2026-12-25. The shortener of round 1 left out what a person types while the agent works, since Claude Code stores that as an attachment. The agents still scored 16 of 16, because the next answers told enough. A fresh agent that ran the skill noticed the hole. The skill's shortener has them now. The one kept in `research/bench` stays as it was, as the record.
- 2026-12-25. An interrupt sent to a script in the background is ignored by the shell. Test Ctrl-C in a real terminal line.
