# Forbidden dependencies

What this project may not borrow, so the run cannot import the hard part instead of building it. `make lint` enforces the parts a machine can see.

- **Any third-party package in `src/`.** The program uses the Python standard library only. The readers and the rules are the hard part.
- **Anything that opens a connection or starts a program in `src/`:** `socket`, `ssl`, `http`, `urllib.request`, `ftplib`, `smtplib`, `asyncio`, `subprocess`, `multiprocessing`, `ctypes`, `webbrowser`, `os.system`, `os.popen`, `os.exec*`, `os.spawn*`, `os.posix_spawn*`, `os.fork`, and `eval`, `exec`, `__import__` or `importlib`, which could hide one. Transcripts are private.
- **ccusage in `src/`.** It is the reference. It runs in checks only.
- **Code from agent-friction, ferret, astern, agentsview or mentor.** Their published test data may be used with its licence, their code may not. ferret has no licence at all.
- **A model, local or remote.** Version 1 uses fixed rules only.
