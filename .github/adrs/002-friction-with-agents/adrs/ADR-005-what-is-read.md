# ADR-005: what is read, and where it goes

Status: decided, 2026-12-25, by the owner: no list of folders for the viewer, no restriction on the skill.

**The viewer reads the usual folders of each agent,** or others that are named: `~/.claude`, `~/.codex`, `~/.copilot`, and what `CLAUDE_CONFIG_DIR` and `CODEX_HOME` say. Nothing is left out.

**It is a program on this Mac and no model.** It opens no connection. Its index holds what was said in all sessions, so it lives outside every repository, in `~/Library/Caches/agent-sessions`, readable by the owner only. The README says how to delete it. Nothing is lost by that, since it is made again from the session files.

**The friction skill reads what it is asked to read.** The person names the project when starting it. Its page says in one sentence that what it reads goes to the provider of the model that runs it.

**Nothing from a real session enters a repository, a commit, a picture, a log or a report.** Checks and pictures use made-up sessions. On the real files only times and counts are taken.
