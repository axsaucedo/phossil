# Spikes 1 to 3: AgentsView at the owner's size, with the allow-list and the look

Run on 2026-12-25 with AgentsView 0.53.0, in the sandbox, on made-up sessions. [make_archive.py](viewer/make_archive.py) writes the archive.

## 1. Good enough at his size? Yes

The archive has 896 session files (237 sessions, 659 helpers), 119,940 calls and 5.5 GB.

| | Time |
|---|---|
| First read of everything | 3 min 9 s, 0.6 GB of memory, 2.6 GB of database |
| Read again with nothing new | 1 s |
| First screen in the browser | 0.5 s |
| Search in what was said, warm | 1 to 3 ms |
| Search in all tool output, warm | 17 to 150 ms |
| Open the largest session, 3,805 calls | 1.1 s, then it scrolls at 60 frames a second |

A word that is in exactly three sessions is found in exactly three. For comparison, one command of version 1 takes a minute on the same files, since it reads them anew each time.

**Its counts against the files.** Calls equal the files exactly for all three agents. So do output tokens. Failures of Claude Code and Copilot are exact. **Failures of Codex are not:** on set 5 it has 7 of 13. In the large archive it has none of 222, but there I wrote the Codex records more simply than Codex does, so only set 5 counts.

**What it does not have:** how long agents waited and for what, who refused a call, and anything that ph sees live. The time of a single call is empty.

**What to know:** helper sessions are folded under the session that started them, and the first screen counts them. The search dialog looks in what was said; the search in tool output is on its command line and in its API. The machine's name is on every row.

## 2. Can it keep the private sessions out? Yes

One line in its settings: `sync_include_cwd_prefixes = ["/work/own"]`. On the small archive 42 of 45 files were read. The planted word and every name of the private projects are nowhere in its database, and not in its log. Without the line they are. Sessions that name no folder are left out too.

## 3. Can it have his look? Yes, without copying its code

Its own settings have dark and light, and no colours of one's own that reach far enough. [neon.py](viewer/neon.py) is 30 lines. It passes the page on and adds [neon.css](viewer/neon.css), which sets colour names and draws one line of light. If a new version renames a colour, that colour falls back to its own dark look and nothing breaks.
