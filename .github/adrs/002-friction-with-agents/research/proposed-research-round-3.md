# Proposed research, round 3: our own viewer, in a ph pane

Proposed on 2026-12-25. The owner did not accept AgentsView, since it is a page in a browser: "what we want here is to have something terminal focused". By his earlier word this round starts at once. **Still his to approve:** the downloads below, any model that reads his real messages, and the decisions at the end.

**The question:** can a viewer in a ph pane do what AgentsView does at his size, look as good as ph, and add what only ph knows?

## The measure

From round 2, on 5.5 GB of made-up sessions: first read 3 min 9 s, again 1 s, search 0.3 s, the largest session 1.1 s, and nothing of the private folders in the index. Calls and tokens were exact. Failures of Codex were 7 of 13, and there was no waiting.

ph's own index already covers thousands of his transcripts, so a viewer has to stand more than two weeks.

## What I run

| | Question | How | The idea fails if |
|---|---|---|---|
| 1 | What is there in the terminal, and what is good about it? | `ph find` and the terminal programs on this Mac at once. Viewers of sessions after his yes to the list | One of them already does it |
| 2 | Which data layer: his own DuckDB extension `agent_data`, version 1's readers, or both? | Added at his word on the same day. The extension as it is, on 5.5 GB: first read, again, search, one session, memory. DuckDB against SQLite as the index, with tool output whole and cut. What the extension lacks for a viewer, and the changes tried in a worktree of its repository, never pushed. Its terminal example is tried too | It is slower than AgentsView, or a search takes over 0.3 s |
| 3 | Is it good to use? | One program in a pane: search as he types, the list with facts beside it, a session read folded, and the first screen with insights | A session as large as his largest opens in over a second, or scrolling lags |
| 4 | Are the counts right? | Against the files, Codex failures and waiting included | One count is wrong and I can't say why |
| 5 | Cells or canvas? | The insights once in cells and once as a picture. The engine at `engine-2d` is only read | The picture says nothing that cells don't |
| 6 | What does ph add? | In a ph of my own with fake agents: past sessions tied to live panes, who waits, and a jump to one | ph's commands don't give enough to tie them |
| 7 | Is the mended skill as good? | One fresh run, graded blind | It finds clearly less than 16 of 16 |

You get one command that opens it in a ph pane on made-up sessions.

About an hour, and about 300,000 tokens, since only question 7 needs a model.

## Downloads that wait for your yes

Single programs from GitHub releases, checked against the checksum there, kept under `tmp/trials`, run in the sandbox with a made-up home. I go on without them.

| Name | Source and file | Version | Size | Why |
|---|---|---|---|---|
| fast-resume | `github.com/angristan/fast-resume`, `fast-resume-2.17.1-macos-arm64.tar.gz` | 2.17.1 | 5 MB | Finds a session to go on with. 200 stars, MIT, updated today |
| claude-history | `github.com/raine/claude-history`, `claude-history-darwin-arm64.tar.gz` | 0.1.83 | 27 MB | Search and a reader in the terminal. 561 stars, MIT |
| Recall | `github.com/OriginalMHV/Recall`, `recall-cli-aarch64-apple-darwin.tar.xz` | 0.1.1 | 0.5 MB | The only small one that says it reads all three agents. 2 stars, MIT |
| 98 Rust crates | crates.io, exactly those in the `Cargo.lock` of `agent_data_duckdb`, first of all `duckdb` and `libduckdb-sys` 1.10505.0, by `cargo fetch --locked` into a folder under `tmp` | as locked | about 40 MB, a guess | To build a changed `agent_data`. 88 of the 186 it needs are on this Mac already |
| lnav | `github.com/tstack/lnav`, `lnav-0.14.1-aarch64-macos.zip` | 0.14.1 | 16 MB | The best known reader of large logs, as a model. 10,869 stars, BSD |

Left out: `coding_agent_session_search` has 1,375 stars and a terminal page of its own, but no standard licence. mnemosyne reads Claude Code only.

## Rules

As before. Models read made-up sessions only. From his real sessions I take sizes and counts. Nothing from a session goes into the repository, a commit, a picture or a log. I never touch his ph.
