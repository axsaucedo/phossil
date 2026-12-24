# Learnings from phase 1

- 2026-12-24. The pyenv shim of python3 writes to /dev/null, and the sandbox refuses that. `make run` finds the real interpreter outside and starts it inside, so the profile needs no exception.
- 2026-12-24. Parsing every line of two weeks takes about 12 seconds of the 25 to 32 in all. No line is skipped unparsed, so every broken line is seen.
- 2026-12-24. ccusage reads only JSON without spaces between fields. The published sets have spaces, and it finds nothing in them.
- 2026-12-24. Some sessions are in two files that start at the same time, all of them subagents. The first record of a copy names another session, or a fork carries `forkedFrom`. That sign settles the order when both files also end at the same time, as whole copies do.
- 2026-12-24. By ADR-001 the file that ends first is the origin. A fork that ends before its origin then takes the shared calls, although `forkedFrom` says it is the copy. Totals do not change, only the session a call is listed under.
- 2026-12-24. A few calls have a second record with another uuid. Calls are counted once by their id as well.
- 2026-12-24. Records of the type `api-request-blob` hold many calls without a time. Some call ids are found only there, and not as a record of a conversation in any older file. They are not counted. What they are is open.
- 2026-12-24. The published sets hold no `toolDenialKind`. Seven results there say in words that the owner refused, and by the table of ADR-001 they count as failed. Phase 3 will miss these refusals on set 2 unless the text counts too.
- 2026-12-24. A `toolDenialKind` that is not in the table, such as `automode-parsing-error`, counts as refused by `other`. None was seen in two weeks.
- 2026-12-24. The first version gave equal rows of `calls` in the order of the lines. A check that shuffles lines found it. Rows are now ordered to the last key.
- 2026-12-24. One check of ours wanted refusals in the published sets. It was wrong, for the reason above, and was corrected.
- 2026-12-24. The default rules of ruff 0.16 are far more than before. `make lint` names its rules. The commit that added lint says it was run, but it failed then; the next one fixes it.
- 2026-12-24. `tests/live.py` was staged too early and is part of commit a616493, whose text does not name it. jq reads only user and assistant records there, because of the blobs above.
- 2026-12-24. `make test` needs about 10 seconds of processor time, but took 55 to 105 seconds of clock at a load above 110.
- 2026-12-24. `make count` goes by path as the brief says, so the sandbox profile at the root counts as a record.
