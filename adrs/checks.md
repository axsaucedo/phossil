# Checks

Scope: `tests/`, `holdout/`, `viewer/checks/`, `docs/guide/demo.py`, `docs/walkthrough/`

Every check drives a real program from outside, on made-up sessions, and says where its expected answer comes from. Nothing runs them by itself: they are run by hand with `make`.

## A check drives the program from outside

The checks of the viewer start `sessions` on a pseudo-terminal with `viewer/checks/pane.py`, press keys and read the screen and the JSON. The checks of version 1 start `python3 -m friction`. None tests one function alone.

## One command runs them all and counts

`make test-all` runs every check that needs no real session and no model. The parts that wait for programs run side by side, and the viewer comes last and alone, since its checks measure time. `tests/total.py` adds up the counts. A check that did not run, or a part without a count, makes it fail. What isn't in it stands with its reason beside the target in the `Makefile`.

## Every check names its source of truth

`viewer/checks/check.py` labels each check `files` (the session files, read again by other code), `program` (version 1, ccusage or ph, run live), `os` (what macOS says), `published` (a published price example) or `ours` (our own rule). `tests/run.py` and `holdout/checks/run.py` use `program`, `data`, `os` and `ours`. Each run prints the count of each label.

Why: a check against our own rule says that the program does what we meant, not that it is right.

## Version 1 is the second opinion on the counts

A check of the viewer runs `friction` on the same made-up sessions and compares calls, failures and refusals. Another compares tokens with ccusage. `src/` and `viewer/readers/` were written apart, so an agreement means something.

## No real session is in the repository

Checks, pictures and films use sessions that scripts write: `docs/guide/demo.py` for the guide and the films, `docs/walkthrough/demo.py` for the walkthrough, and the checks their own. Every program gets a made-up home folder with `--home`. `make check-live` alone reads real sessions, and prints only the name of each comparison and equal or not.

## Four sets with answer keys are copied, one is ours

`tests/keys/blind` and `blind2` and `holdout/keys/blind3` and `blind4` are made-up Claude Code sessions with planted problems and answer keys, copied unchanged from agent-friction under its MIT licence. `holdout/keys/blind5` is our own, written by `holdout/keys/blind5/make_sessions.py` from its stories. The files in their `repo/` folders are data: nothing there is run, and a `CLAUDE.md` there is not an instruction.

## Holdouts are written apart from the code

`holdout/` holds checks and sets that the builder of a feature does not read while building it. A set is scored once, and the builder is told the totals only.

## A check is never weakened to make it pass

A check that fails is fixed in the program, or named as failing. A difference that is accepted is written down where a reader of the numbers finds it.

## The pictures are drawn by scripts from the real programs

`docs/film.py` types into the real `sessions` on the made-up sessions and writes the films of the README. `docs/walkthrough/render.py` runs the commands of `WALKTHROUGH.md` and writes its pictures. A picture is drawn again after a change, never edited.
