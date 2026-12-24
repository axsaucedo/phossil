# Proposed research

Run `2026-12-24-friction-miner`. The desk research is in the research page. This page says which of its claims the build rests on, and how each one is tried by hand before a design is written.

## The question

What is the smallest tool that reads the session files of Claude Code, Copilot and Codex, and gives counts that agree with sources we did not write, without letting any text out?

## What exists already

The page lists five tools and one built-in command. None groups causes over all three agents. Two things are used from outside: ccusage as the reference for tokens, and the published answer keys of agent-friction as test data. No code is taken from any of them.

## The gate

The reference comes first. If ccusage can't be shown right on closed days, token counts lose their outside check and the design changes.

## Spikes

Each one is the smallest script that can answer, and lives in `spikes/` with a short note of its result. Scripts print counts and category names only. They never print message text, commands, titles, paths or project names. A field name or a tool name is printed only if it is on a fixed list in the script, since a JSON key can be a path and a tool name can be internal. The rest is counted as "other".

1. **reference**: does a small counter equal ccusage (offline) on closed days, for each agent that ccusage reads? Where is ccusage itself wrong, on made-up files with a known answer? What do repeated records do to the count?
2. **claude-format**: which fields carry the project, the time, the order of calls, the parent of a subagent, a failure, a refusal and who refused, and a stop by the owner? Does a refusal carry the error flag too? Are old files deleted or rewritten, which would break pointers and the comparison of two periods?
3. **copilot-format** and **codex-format**: the same questions. Is it true that Codex marks every call as completed? What in its output shows a failure?
4. **waiting**: from the recorded start and end of calls, how often do sleeps, repeated status checks and background or parallel calls happen, and how are hours added up without counting the same minute twice? `ferret polling` is dropped as a second opinion: it has no licence, and it would mean running a stranger's program over private data.
5. **answer-keys**: what do the first two `agent-friction` sets ask for, how are points given, and how many can fixed rules find? The builder sees only `blind` and `blind2`, handed over by the holdout worker with the published scores for set 2. Sets `blind3` and `blind4` stay with that worker.
6. **privacy**: a connection from Python works outside `sandbox-exec` and fails inside it with the network denied. The same with writes to the three agent folders. The tool can still read the sessions there.

Spikes 2 and 3 also try a rule for corrections in words, a cause key that means the same over agents and projects, and a way to give each group its share of tokens. ccusage can check the total and not the share, so the share is our own rule and is labelled so.

## The stop

The answer-key target is 9 of the 16 points on set 2. If rules can't get near what the plain scan of agent-friction finds there, the finding goes to `DECISIONS.md` and version 1 becomes the smaller honest thing: counts, without claims about cause.

## When research is done

When each version 1 intent has a named field or rule behind it, for each agent, and a named source for its expected answer. Anything that has none is written down as such, and the output says it.
