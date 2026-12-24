# Proposed research

Run `2026-12-24-friction-miner`. The desk research is in the research page. This page says which of its claims the build rests on, and how each one is tried by hand before a design is written.

## The question

What is the smallest tool that reads the session files of Claude Code, Copilot and Codex, and gives counts that agree with sources we did not write, without letting any text out?

## What exists already

The page lists five tools and one built-in command. None groups causes over all three agents. Two things are used from outside: ccusage as the reference for tokens, and the published answer keys of agent-friction as test data. No code is taken from any of them.

## The gate

The reference comes first. If ccusage can't be shown right on closed days, token counts lose their outside check and the design changes.

## Spikes

Each one is the smallest script that can answer, and lives in `spikes/` with a short note of its result. Scripts print counts, field names and fixed category names only. They never print message text, commands, titles, paths or project names.

1. **reference**: does a small counter equal ccusage on closed days, for each agent that ccusage reads? Where is ccusage itself wrong, on made-up files with a known answer? What do repeated records do to the count?
2. **claude-format**: how are failures, refusals, who refused, stops by the owner, and subagents recorded? Which fields carry each, over how many versions?
3. **copilot-format** and **codex-format**: the same questions. Is it true that Codex marks every call as completed? What in its output shows a failure?
4. **answer-keys**: what do the keys of the first two `agent-friction` sets ask for, how are points given, and how many can fixed rules find? The builder opens only `blind` and `blind2`. Sets `blind3` and `blind4` stay with the holdout worker.
5. **privacy**: does macOS `sandbox-exec` with the network denied stop a connection from Python, and can the tool still read the sessions under it?

## When research is done

When each version 1 intent has a named field or rule behind it, for each agent, and a named source for its expected answer. Anything that has none is written down as such, and the output says it.
