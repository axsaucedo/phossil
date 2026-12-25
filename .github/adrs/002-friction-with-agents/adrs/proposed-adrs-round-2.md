# Proposed decisions, round 2

> **Not approved, 2026-12-25.** The owner wants the viewer in the terminal, in ph, and not a page in a browser. The numbers on AgentsView stay as the measure. See [the third round](../research/proposed-research-round-3.md).

Proposed on 2026-12-25, after [the findings](../research/round-2-findings.md). **Nothing here is decided.** They replace [the first ones](proposed-adrs.md), which you did not approve. See it running first; the command is at the top of the findings.

Two ADRs, six decisions. My recommendation is in bold.

## ADR-003: AgentsView is the viewer

**1. Which viewer?**

- A: AgentsView as it is. Nothing to keep up. It has a dark mode, not your neon.
- **B: AgentsView with your look on top.** A stylesheet and a server of 30 lines. An update of AgentsView can undo some colours, and then a line needs a change.
- C: our own. Everything as you want it, and weeks of catching up with something that already works.

**2. Which sessions may it read?** It is a program on this Mac and no model, but it copies their text into its own database.

- **A: only the folders you list.** Your private folders stay out, since you never list them. A new project is missing until you add its folder.
- B: everything. Nothing is missing, and the text of your private folders is in the copy.

**3. Where do you look at it?**

- **A: in the browser.** It is what AgentsView is made for.
- B: also a search in a ph pane, from the spike. Worth it if you miss tool output in `ph find`.
- C: in a ph pane only, perhaps on engine-2d later. That is our own viewer again.

## ADR-004: the friction analysis is a skill

**4. What form?**

- **A: one skill folder in this repository, linked into the skill folders of your harnesses.** You ask for it when you want it. No schedule and no list that remembers.
- B: the same, in your skills marketplace. Better once it has proved itself on real work.

**5. What may it read?** This one is about a model reading your text. It stays closed until you decide.

- **A: only the project you name, each time you ask.** An agent on your Claude plan sends that text to Anthropic. For your Codex and Copilot sessions that would be new.
- B: as A, but only Claude Code sessions. They went to Anthropic already.
- C: made-up sessions only. Then the skill has no use yet.

**6. What happens to version 1?**

- **A: it stays in the repository and nobody works on it.** It still counts waiting and refusals, which AgentsView does not.
- B: delete it. Less to look at, and those two counts are gone.
