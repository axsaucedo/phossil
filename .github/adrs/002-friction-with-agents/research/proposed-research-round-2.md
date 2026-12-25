# Proposed research, round 2: a session viewer

Proposed on 2026-12-25. The owner asked for this round the same day and let it start without another yes. **Still his to approve:** the downloads below, any model that reads his real messages, and the decisions at the end.

**What he wants:** see insights, and easily search and explore sessions, in a visually pleasing way. The friction analysis becomes a simple skill that a harness runs.

**The question:** is AgentsView already that viewer? If not, is it enough to add to it, or should we build one?

## What I know before starting

AgentsView 0.53.0 reads all three agents, has search, a dashboard, a dark mode, a command line with JSON, and a setting that reads only the folders you list. It is free to change (MIT) and was updated today. My guess is that using it is enough for most of this, and that the look and ph are what it lacks. The round tries to prove that guess wrong.

## What I run

| | Question | How | The idea fails if |
|---|---|---|---|
| 1 | Is AgentsView good enough at your size? | A made-up archive as large as your last two weeks, helpers included. I time the first read, a search, and opening the largest session, and look at every screen | A search takes over a second, or a large session doesn't open |
| 2 | Can it keep your private sessions out? | Its folder list, on made-up folders. I look for the refused text in its database | Any of it is in there |
| 3 | Can it have your look? | Its own settings first, then the smallest change from outside | It needs a copy of its code that we must maintain |
| 4 | What would our own be like? | A small page of our own on the same archive: search as you type, a first screen, one session. In purple neon | It is slower, or it is only prettier |
| 5 | Where do you look at it? | The browser page, and the same search in a ph pane | The pane can't show a session well |
| 6 | Is the skill simple? | One skill file with the one-page instruction and the shortener. A fresh agent runs it on a made-up set, graded blind as in round 1 | It finds clearly less than 16 of 16 |

You get one command to look at the result, on made-up sessions.

About an hour, and about half a million tokens, since only question 6 needs a model.

## Downloads that wait for your yes

Nothing here is needed for the six questions. They would show whether another viewer is better than AgentsView. All are single programs from GitHub, checked against the published checksum, kept under `tmp/trials`, and run in the same sandbox as before.

| Name | Source | Version | Size | Why |
|---|---|---|---|---|
| Omnilogue server | `github.com/jhlee0409/omnilogue`, `cchv-server-macos-arm64.tar.gz` | 2.2.6 | 16 MB | The next most used viewer for all three agents. 2,387 stars, MIT |
| claude-view | `github.com/tombelieber/claude-view`, `claude-view-darwin-arm64.tar.gz` | 0.46.5 | 19 MB | Shows agents live. 129 stars, MIT |
| claude-history | `github.com/raine/claude-history`, `claude-history-darwin-arm64.tar.gz` | 0.1.83 | 27 MB | Lives in a terminal, so in a ph pane. 561 stars, MIT. No Copilot |

Not on the list: claude-devtools reads Claude Code only, Agent Sessions is a Mac app that I can't put in the sandbox with a made-up home, and coding_agent_session_search has no standard licence.

## Rules

As in round 1. Models read made-up sessions only. From your real sessions I take sizes and counts. Nothing from a session goes into the repository, a commit, a picture or a log.
