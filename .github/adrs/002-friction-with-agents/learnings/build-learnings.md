# Learnings of the build

- 2026-12-25. SQLite's full-text index answers in 1 to 60 ms over a whole history. DuckDB's scan took 300 to 700 ms on a sixth of that.
- 2026-12-25. SQLite can delete from a full-text index without its text only if it keeps the size of each entry. The two options exclude each other.
- 2026-12-25. A file that is written anew with the same length and the same number of lines looks like a file that grew by nothing. The end of what was read is compared now.
- 2026-12-25. The first `--index` would have dropped tables in any database it was given. The index has a mark of its own now, and another file is refused.
- 2026-12-25. The checks start about 120 short processes. At a load of 500, mostly the endpoint scanner's, each took 10 s. Timings from that hour do not count.
