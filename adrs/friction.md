# Friction

Scope: `skills/friction/`, `src/friction/`, `friction.sb`, `FORBIDDEN.md`

Two ways to ask what keeps going wrong in a project. The skill lets a model read the sessions and the project and name causes. The program of version 1 counts by fixed rules and names no cause. The skill is the product. The program stays as it is, since the checks of the viewer compare their counts with it.

## Finding and counting is a program, saying why is a model

No model is in `sessions` or in `friction`. Why something fails needs reading and judgement, so that part is `skills/friction/SKILL.md`, a page that any agent can follow.

Why: on sets of sessions with known causes the rules found 6 of 16 points and tools with a model 11 to 16.

## The skill has a reader of its own

`skills/friction/shorten.py` reads the sessions of one project and writes short texts for the agent. It does not use `sessions`, so the skill works where the viewer is not installed. Two readers follow each change of a format, which is the price.

## The skill names a cause only after opening the project

The page tells the agent to open the script, the configuration or the test before it names a cause, to list what a hasty reader would report and why not, and to write "not tried" beside a change that it did not try. It changes nothing in the project.

## What the skill reads leaves the machine

It goes to the provider of the model that runs the skill, and the page says so in its first paragraph. Quotes stay in the report, never in a commit, an issue or a message.

## Version 1 reads, judges, prints and keeps nothing

`src/friction/read/` has one reader for each agent, `src/friction/rules.py` gives each call a target, a symptom and its signals, `src/friction/tables.py` counts and groups, and `src/friction/cli.py` prints a page or JSON. It stores nothing and reads the files again each time. The exact rule for each count is in `.github/adrs/001-friction-miner/adrs/ADR-001-read-judge-print.md`.

## Version 1 runs in a sandbox, with the standard library only

`make run` starts it under `sandbox-exec` with `friction.sb`, which refuses the network and every file write. `FORBIDDEN.md` lists the imports and calls that `src/` may use, and `make lint` refuses the rest.

Why: session text is private, and this way macOS and a list show that it cannot leave.

## Version 1 shows text only when asked

Only `show --text` prints text of a session. Every other command shows counts, names of tools, projects, commands and files, and places in session files.
