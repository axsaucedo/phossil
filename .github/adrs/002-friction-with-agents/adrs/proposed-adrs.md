# Proposed decisions

Proposed on 2026-12-25, after [the findings](../research/round-1-findings.md). **Nothing here is decided.** Read [WHAT-IT-COULD-BE.md](../WHAT-IT-COULD-BE.md) first; it shows the same thing from your side.

Three ADRs, seven decisions. My recommendation is the option in bold.

## ADR-003: an agent finds, code prepares and counts

**1. Who finds the friction?**

- A: take a tool that exists. None beat the plain agent, and the best one reads Claude Code only.
- **B: one fresh agent with our one-page instruction.** 16 of 16 on every set. It costs tokens, and two runs word things differently.
- C: rules, as in version 1. Free and repeatable, and it found 3 or 4 of 16.

**2. What stays fixed code?**

- **A: two things. Shorten the sessions to what tells something, and count facts: sessions, calls, tokens, failures and waiting, by agent and project.** Version 1's readers and counts do most of it. Its grouping, ranking and guessed causes are no longer used.
- B: the counts also tell the agent where to look. It saved nothing in the spike.
- C: no code. The agent reads raw files. Works for a small week. Three projects at once were too much for it.

## ADR-004: what an agent may read

An agent on your Claude plan sends what it reads to Anthropic, as your sessions themselves already did. Only a model on this Mac would avoid that, and nobody tested one.

**3. Which sessions?**

- **A: only projects that you name, one by one.** Everything else stays out, with no need to recognise it. A new project is out until you add it. Your private sessions stay out because you never name them.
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

- **A: one project and one week, started by `ph auto`.** About 50,000 to 100,000 tokens for a middle project. A week with few sessions is skipped without an agent.
- B: each hour. About a million tokens a day, and one hour can't show that something came back.
- C: only when you ask. The cheapest. It depends on you remembering.

**7. What happens with a finding?**

- **A: you read the report in ph and write yes or no beside each finding. An agent then makes each yes on a branch, and you merge.** A list for each project remembers what was found, what you said and what was changed. The next pass says whether it came back. It never says "fixed" after one quiet week, since in the spike two of three traps stayed quiet without any change.
- B: it opens issues by itself. Faster, but a wrong finding becomes work for someone.
- C: it changes instructions by itself. Our agent had one wrong statement at most in a report on easy sessions, and real ones are harder. So no.

## What is not decided here

- **What ph sees live** (an agent that waits, hangs, or never read your message). ph's log has it already. It belongs in ph and not in a weekly report, so I leave it to you as an idea for ph.
- The files, the commands and the checks. They are in the plan, which I write after you decide.
