# Learnings of the second round

- 2026-12-25. AgentsView names all its colours as variables, and one layer of them is meant for a page around it. 20 lines of colours, put in by a page server of 40 lines, give it the purple neon. Its code is not copied.
- 2026-12-25. AgentsView sends telemetry unless `AGENTSVIEW_TELEMETRY_ENABLED=0` is set. All runs here set it, and the sandbox refuses the network anyway.
- 2026-12-25. Its "Generate" button for an insight starts an agent program that reads sessions. That is a model reading session text, so it needs his word before it is used on real ones.
