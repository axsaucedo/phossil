# Learnings of the research

- 2026-12-25. The bench is too easy for the plain agent: five variants score 15 or 16 of 16. The next bench needs longer and messier sessions, with fewer problems for each page.
- 2026-12-25. A control run changes the answer. Spike 2 without it says that three of three changes helped. With it, one of three.
- 2026-12-25. The token count that a finished worker reports is the size of its last context. For a worker that ran out of room and went on from a summary it is far too low: 94,503 reported, about 490,000 used.
- 2026-12-25. Opening the repository makes the difference between a symptom and a cause. Tools that never open it propose a rule for a file that should be fixed.
- 2026-12-25. A stand-in for the `claude` program that puts each prompt in a file, and a worker that answers, makes tools with a model run without a key or an account.
- 2026-12-25. Set 5 is graded by the same rules as sets 3 and 4, but the reports about it are in `tmp`. Whoever tunes the instruction must not read them.
