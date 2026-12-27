# Forbidden dependencies

**This list is about version 1 in `src/`.** The viewer uses what [adrs/viewer.md](adrs/viewer.md) names: the reader crate, SQLite and a few small crates.

What version 1 may not borrow, so that the hard part is built here and not imported, and so that session text cannot leave. `make lint` enforces the parts a machine can see.

- **Any third-party package in `src/`.** The program uses the Python standard library only. The readers and the rules are the hard part.
- **Any import in `src/` that is not on this list:** `argparse`, `bisect`, `collections`, `dataclasses`, `datetime`, `functools`, `glob`, `hashlib`, `heapq`, `itertools`, `json`, `operator`, `os`, `pathlib`, `re`, `shlex`, `sys`, `time`, `typing`, `zoneinfo`, and `friction` itself. None of them opens a connection. Transcripts are private.
- **Starting a program or hiding an import in `src/`:** `os.system`, `os.popen`, `os.exec*`, `os.spawn*`, `os.posix_spawn*`, `os.fork`, `eval`, `exec`, `compile` as a bare name, `__import__`.
- **ccusage in `src/`.** It is the reference. It runs in checks only.
- **Code from agent-friction, ferret, astern, agentsview or mentor.** Their published test data may be used with its licence, their code may not. ferret has no licence at all.
- **A model, local or remote.** Version 1 uses fixed rules only.
