# Learnings of the build

- 2026-12-25. The made-up outputs were far too long. In the owner's whole history tool output is a small part and most of it is short, so all of it can be searched. Measure on the real thing before a limit is set, even if only as numbers.
- 2026-12-25. SQLite's full-text index answers in 1 to 60 ms over a whole history. DuckDB's scan took 300 to 700 ms on a sixth of that.
- 2026-12-25. SQLite can delete from a full-text index without its text only if it keeps the size of each entry. The two options exclude each other.
- 2026-12-25. A file that is written anew with the same length and the same number of lines looks like a file that grew by nothing. The end of what was read is compared now.
- 2026-12-25. The first `--index` would have dropped tables in any database it was given. The index has a mark of its own now, and another file is refused.
- 2026-12-25. The checks start about 120 short processes. At a load of 500, mostly the endpoint scanner's, each took 10 s. Timings from that hour do not count.
- 2026-12-25. A fresh worker with 45 minutes found 33 faults that 25 checks of the builder did not. The builder checks what he thought of. The worst ones came from odd records: a date cut in the middle of a letter ended the thread that writes.
- 2026-12-25. Before mending what depends on real records, count how often they occur. Some Codex failures were told only in the output, a part of the cached tokens of Claude Code were for an hour, and half emojis and mixed Codex records did not occur at all.
- 2026-12-25. Copilot tells a refusal twice, as a refusal and as a failed call. Version 1 counts both.
- 2026-12-25. A Codex fork repeats old token totals with new times. The running total and the session it comes from name an answer.
- 2026-12-25. ccusage offline gives no price for models newer than itself and says nothing about it. Its token counts are right.
- 2026-12-25. One old check changed on purpose: a search of only signs such as * listed everything and finds nothing now.
- 2026-12-25. The insights took 4.9 s at the first look, since SQLite read whole rows with long commands. An index that holds the counted columns brought it to 1.6 s cold and 0.2 s warm.
- 2026-12-26. Writing the guide on a small story with a real project folder showed three flaws that 34 checks did not: the command to go on was cut at its end, helpers stayed hidden while words were typed, and long paths hid the names of files.
- 2026-12-26. A reader who had only the guide found an example that stood on the wrong session, and a command that broke when it was copied. The builder had run both and seen neither.
- 2026-12-26. The skill asks good questions of a made-up story: it found that the times of the helpers in it did not fit. The story had to be mended, not the skill.
