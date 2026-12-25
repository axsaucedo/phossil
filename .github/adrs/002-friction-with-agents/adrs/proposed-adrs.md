# Proposed decisions

> **Superseded on 2026-12-25, never approved.** The owner chose a session viewer instead, with the friction analysis as a simple skill. See [the second round](../research/proposed-research-round-2.md).

Proposed on 2026-12-25, after [the findings](../research/round-1-findings.md). **Nothing here is decided.** Read [WHAT-IT-COULD-BE.md](../WHAT-IT-COULD-BE.md) first; it shows the same thing from your side.

Three ADRs, seven decisions. My recommendation is the option in bold.

## ADR-003: an agent finds, code prepares and counts

**1. Who finds the friction?**

- A: take a tool that exists. None beat the plain agent, and the best one reads Claude Code only.
- **B: one fresh agent with our one-page instruction.** 16 of 16 on every set. It costs tokens, and two runs word things differently.
- C: rules, as in version 1. Free and repeatable, and it found 3 or 4 of 16 today, 6 when it was built.

**2. What stays fixed code?**

- **A: two things. Shorten the sessions to what tells something, and count facts: sessions, calls, tokens, failures and waiting, by agent and project.** Version 1's readers and counts do most of it. Its waiting count misses some waits in Codex, so the build checks that again. Its grouping, ranking and guessed causes are no longer used.
- B: the counts also tell the agent where to look. It saved nothing in the one run I made.
- C: no code. The agent reads raw files. Works for a small week. With three projects at once it cost half as much again and ran out of room twice.

## ADR-004: what an agent may read

An agent on your Claude plan sends what it reads to Anthropic. Your Claude Code sessions went there already. **Your Codex and Copilot sessions did not: their text would go to Anthropic for the first time.** Only a model on this Mac would avoid that, and nobody tested one.

**3. Which sessions?**

- **A: only projects that you name, one by one.** Everything else stays out, with no need to recognise it. A new project is out until you add it. Your private sessions stay out because you never name them. For each project you also say whether Codex and Copilot sessions count.
- B: all but the folders you exclude. Less work, but one forgotten folder is read.
- C: none. Then it stays with made-up sessions, and there is no miner.

**4. How is that kept?**

- **A: code copies the shortened text of the named projects into one private folder, and the agent may open only that folder and the repository of the project.** It is refused the real session folders and the web. The build tests that refusal before the first real pass.
- B: the instruction says so. Nothing to build, and nothing stops a mistake.

**5. What may a report quote, and where does it live?**

- **A: short quotes, 200 characters at most, in a report in your home folder, outside of every repository.** The shortened text is deleted after the pass. Commits, issues and pictures get the finding in the agent's own words and never a quote.
- B: no quotes at all. Safer, but you can't check a finding without opening the session.

## ADR-005: once a week in ph, and nothing changes without your yes

**6. When, and on what?**

- **A: one project and one week, started by `ph auto`.** About 150,000 tokens for a project of the size of the made-up ones. A small check skips a quiet week, so no agent starts. The sessions of helpers that your agents start stay out at first, since they hold more calls than the main ones.
- B: each hour with enough activity, as you once described it. At least 40,000 tokens each time, and one hour can't show that something came back.
- C: only when you ask. The cheapest. It depends on you remembering.

**7. What happens with a finding?**

- **A: you read the report in ph and write yes or no beside each finding. An agent then makes each yes on a branch, and you merge.** A list for each project remembers what was found, what you said and what was changed. The next pass says whether it came back. It never says "fixed" after one quiet week, since in the spike two of three traps stayed quiet without any change.
- B: it opens issues by itself. Faster, but a wrong finding becomes work for someone.
- C: it changes instructions by itself. Our agent had one wrong statement at most in a report on easy sessions, and real ones are harder. So no.

## What is not decided here

- **What ph sees live** (an agent that waits, hangs, or never read your message). ph's log has it already. It belongs in ph and not in a weekly report, so I leave it to you as an idea for ph.
- **How findings feed a software factory.** The yes list is one Markdown file for each project, so a factory could take it as a source later. I would first see whether the findings are any good.
- **A line in ph's sidebar, or a plugin.** A page you open is enough for a weekly report.
- The files, the commands and the checks. They are in the plan, which I write after you decide.
