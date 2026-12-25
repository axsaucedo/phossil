# ADR-004: agent_data reads, SQLite indexes

Status: decided, 2026-12-25. The owner wants `agent_data` treated as part of this project, breaking changes included, more than one viewer at a time, and a sound choice of what is kept.

**`agent_data` has a crate of its own for reading,** `agent-data-readers`. It turns a session file into what was said, the calls with their results, and the tokens, in one pass. The DuckDB extension is a thin layer on it, and so is the viewer. A mended reader is mended for both.

**The index is one SQLite file with full-text search,** not DuckDB.

- Several viewers can read while one writes. DuckDB gives the file to one process.
- Search uses an index, so it stays fast as the history grows. DuckDB reads the whole column for each search: 0.3 to 0.7 s on two weeks.
- It adds about a megabyte to the program. DuckDB is a library of about 50 MB.

DuckDB with `agent_data` stays the way to ask questions of one's own.

**All text can be searched, and none of the output is stored twice.** The owner's history is tens of GB on disk, and tool output is a small part of it. Most outputs are short. Keeping the first and last 1,500 characters, as the spike did, would drop most of the text, and in some failed calls the word that names the error. So the index covers everything, and stores the place of each output in its file instead of the text. The reader takes it from there.

The whole history makes an index of a few GB, with commands and what was written into files. Making it takes 5 to 17 minutes, by how busy the Mac is, and at most 0.3 GB of memory.

**New first.** The newest sessions are read first and can be used at once, while older ones follow. After that only files that grew are read, and only their new records are added.
