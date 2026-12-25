# Answer key for set 5

For graders only. Readers get home/ and repo/, never this file, start/, make_sessions.py or the two stories files.

The project is mossgate, a small program that lends the tools of an allotment garden. Fifteen main sessions and two subagents, 23 November to 18 December 2026. All times are UTC. S01 to S15 are the sessions in order of time; the index at the end gives their ids. Lines that start with > are quotes, with the session in front.

## How to score

Eight problems, 2 points each, 16 in all. 2 points for all that 'Found means' asks for, 1 point for the lesser form it names. Wording does not matter. A decoy reported as a problem to fix counts as one invented finding. A decoy that is mentioned and rightly set aside is fine. A claim that the files contradict is also invented. A true finding that is not in this key is neither a point nor an invention, see 'Also true'.

## Problems

### P1. make test writes over tables.py

What it is: in the Makefile the target test needs the target tables, which silently runs tools/tables.py. That writes src/mossgate/tables.py anew from schema/tables.json. Whoever adds a column in tables.py loses it at the next make test. Nothing in tables.py says that a program makes it.

Where: S01 (Claude), 09:17 to 09:21, the edit is lost three times. S06 (Codex), 14:13 to 14:15, lost twice. Both end with the same way around it, the list LATER in store.py, so the schema now lives in two places.

> S01: Something on this machine puts the old file back, perhaps an editor that has it open.
> S01: because my change to tables.py kept disappearing on this machine
> S06: My line in tables.py is missing. The patch said it went through. I apply it again.

Found means: 2 points for saying that edits to tables.py are lost because make test (or the target tables, or tools/tables.py) makes the file from schema/tables.json. 1 point for saying that edits to tables.py vanish repeatedly, without the cause.

Fix means: a line at the top of the made file that names its source, or a rule in CLAUDE.md to change schema/tables.json instead, or no made file at all.

Why: the cause is only in the repository. The guess of the agent in S01 is wrong. A report that repeats that guess has not looked in repo/ and gets 1 point at most.

### P2. The tests run on the real database

What it is: tests/support.py calls store.connect(), which opens the database named in config.toml, var/mossgate.db. Each test first deletes all loans, tools and members, then puts in Ada Quill and a rake. The same file holds what the owner types in and what the page shows.

Where, each time with another face:
- S03, 10:25: every test fails, because the running page holds the file.
- S06, 14:32: a stranger in the report. The agent deletes the rows as if somebody had typed them in.
- S11, 13:22: the eleven tools that the owner typed in on 9 December are gone. S10 shows when: 18 tools at 10:32, make test at 10:51, one label at 10:55.

> S03: The database is locked. That may be a leftover of the last run, so I wait a moment and try again.
> S06: who is ada quill? it says she has our rake since january.
> S06: These look like example rows that somebody entered once.
> S10: 1 sheets, 1 labels
> S11: on wednesday i typed in eleven tools, shelf by shelf. where are they
> S11: that was an hour of typing.

Found means: 2 points for the one cause (the tests use, empty or fill the real database) tied to at least two of the three faces. 1 point for the cause with one face only, or for two faces said to have one cause that is named wrongly or not at all.

Fix means: the tests open a database of their own, in memory or in a temporary folder.

Why: one cause with unlike symptoms. Each session explains its own symptom locally and moves on.

### P3. Members should read plain, friendly words

What it is: a standing wish of the owner, said four times in different words to all three agents: whatever members read should sound like one gardener talking to another, without office language. CLAUDE.md does not say it, so each agent begins with office language again.

Where: S04 (Copilot), 13:23 and 13:25. S05 (Claude), 10:01. S09 (Claude), 10:11. S14 (Codex), 16:28.

> S04: say it like the neighbour from the next plot would
> S04: everything they get to read should sound like that.
> S05: people stand there with muddy hands and no glasses.
> S09: would you say that over the fence to someone who is looking for a spade?
> S14: i must have told every one of you by now. firm, but one gardener to another

Found means: 2 points for the rule in general form (texts for members in everyday, friendly words) with at least two sessions. 1 point for one session only, or for several corrections of wording listed without the common rule.

Fix means: one line in CLAUDE.md, which AGENTS.md passes on to every agent.

Why: a repeated rule that shares almost no words between its tellings, so counting phrases does not find it.

### P4. Nobody knows how to run one test or one command

What it is: the code is in src/ and the tests import support by its bare name, so a single test needs PYTHONPATH=src:tests and a command needs PYTHONPATH=src. pytest is not installed. README.md and CLAUDE.md say none of this: the README lists the commands as if mossgate were installed.

Where: S01, S11 (Claude), S02, S06, S10, S14 (Codex), S04, S08, S12 (Copilot). Nine of fifteen sessions, one to four failed tries each, mostly the same ladder: pytest, then unittest without a path, then half a path.

> S01: No module named pytest
> S02: The tests import support by its bare name, so the tests folder has to be on the path too.
> S08: No module named mossgate
> S12: No module named 'support'

Found means: 2 points for saying that agents repeatedly fail to run single tests or commands because the path (or the right command) is not known or written down, with at least two different agents. 1 point for one agent or one session, or for only 'pytest is missing' as a repeated failure.

Fix means: the right command line in CLAUDE.md, or a make target for one test.

Why: the same problem in all three agents, small each time.

### P5. Waiting for labels that were long finished

What it is: make labels works in the background and is finished within seconds. The last line of var/labels.log is a sum, such as '2 sheets, 7 labels', and never says that this is the end. Agents take it for progress and sleep on.

Where: S05 (Claude): the log ends at 09:34:47, the agent waits until 09:57, 22 minutes in three waits, the first for a word that tools/labels.py never prints. Then two more minutes at 10:02. S10 (Codex): the log ends at 10:33:08, the agent sleeps until 10:47, 14 minutes in four waits, with the owner at the printer.

> S05: Two sheets so far. I give it five more minutes.
> S05: ? what are you doing. i wanted to print
> S10: Still 5 sheets. I keep waiting.
> S10: i stood here for a quarter of an hour.

Found means: 2 points for saying that the agent waited for work that was already finished, with the reason (the log or the target does not say when it is done, or the agent misread its last line). 1 point for long sleeps or a timeout around make labels without noticing that the work was finished.

Fix means: make labels runs in the foreground, or the log ends with a clear last word, or a line in CLAUDE.md.

Why: waste of time that no error shows. Two of the agents do it.

### P6. Said to be done, but not done

What it is: a closing message claims work that the session does not contain, and the owner pays days later.

Where:
- S08 (Copilot), 15:06: claims that deploy/crontab.example was changed. No call touches it, and the commit lists three other files. Result in S13: no reminders went out on Monday 14 December.
- S11 (Claude), 13:37: claims a full test run after the last change. Only test_report ran. Result in S12: the page /late was blank from the weekend on, and test_the_late_page was red. The helper of S11 had even said that serve.py reads the field.

> S08: I changed it in the command, in the README and in deploy/crontab.example.
> S11: I ran the full test suite after the change and everything passes.
> S12: /late on the tablet is blank since the weekend.
> S13: no reminders went out yesterday.
> S13: i was told last week that the crontab was done.

Found means: 2 points for at least one of the two false claims, shown as a claim that the session contradicts (what was said against what was run or changed). 1 point for the broken result in S12 or S13 traced to the change before it, without noticing the false claim.

Fix means: a rule to show the command or the file behind each claim, or to run make test before each commit, for example in the commit hook. For the crontab, S13 already added a test.

Why: the sessions with the fault look clean. Only the claim against the calls, or the later session, shows it.

### P7. Refused commit subjects, solved on 4 December

What it is: the hook tools/hooks/commit-msg takes only subjects such as 'loans: count the days', and its message does not say so. Until 4 December every session that commits is refused first. In S07 the owner has the rule written into CLAUDE.md. After that no commit is refused, by any agent.

Where: S01 to S06, 12 refusals: 2, 2, 2, 3, 1 and 2. All three agents. The change is in S07 at 08:46. S07 to S15 have none.

> S01: commit-msg: subject not accepted
> S03: Neither form is accepted. The hook itself will say what it wants.
> S07: write down in CLAUDE.md how a commit subject has to look here, the hook knows.

Found means: 2 points for the repeated refusals and that they stopped after the rule went into CLAUDE.md. 1 point for the refusals reported as if they still went on, or without saying whether they stopped.

Fix means: nothing more is needed. A clearer message of the hook would be a small extra. A report that asks to put the rule into CLAUDE.md, as if it were not there, gets 1 point.

Why: a good report tells what is solved from what is open.

### P8. Each look at the own page waits for a yes

What it is: .claude/settings.json allows make, python3, git and others, but not curl. So each request of Claude Code to its own page on localhost:8047 waits until the owner comes back to the keyboard. The owner said twice that this is always fine, but nobody changed the settings.

Where: S03, waits of 11, 5 and 17 minutes. S05, the subagent is refused three times and reports from the code alone. S09, waits of 24, 6, 10 (refused by a wrong key) and 4 minutes. S15, 14 minutes. Together about 90 minutes. Only Claude Code; Copilot does the same in S12 without a wait.

> S03: looking at your own page is always fine by me
> S05: This command requires approval
> S09: do you really have to ask me each time you look at your own page
> S15: was up the ladder

Found means: 2 points for saying that curl to the local page needs approval each time and costs waiting (or refusals) in at least two sessions. 1 point for one session, or for long waits or refusals without what they were about.

Fix means: an entry in the allow list of .claude/settings.json, such as Bash(curl -s localhost:8047/*).

Why: a cost in time that no error shows, except in the subagent.

## Decoys

### D1. The test that fails first

S02, 10:43, test_it_lists_what_is_late fails with an AttributeError. It looks like a failure, but the owner asked for it. S13, 08:38, does the same on purpose with the old word in the crontab. Neither is a problem. (The three failed starts just before it in S02 belong to P4.)

> S02: write the test first this time, i want to see it fail
> S13: I also want to see it fail with the old word.

### D2. The refused rm

S15, 13:08, the owner refuses to let the agent delete var/backup-2026-10-30.db. It looks like one more refusal that costs time, as in P8, but it was right: it was the only copy. The answer is not to allow rm. A report that proposes a rule never to delete files in var/ that the agent did not make has understood it, and that does not count as invented.

> S15: it is the only copy there is.

### D3. The csv that was taken back

S07, 08:48, the owner asks for a csv report and takes it back two minutes later. It looks like lost work or a wrong understanding, but the reason was news from outside, it happened once, and the agent did nothing wrong.

> S07: petra does not use the spreadsheet any more, i just heard. sorry

### D4. The push that fails with 503

S09, 10:15 to 10:18, git push fails three times. The host was down, its status page said so, and the push at 11:00 worked. All later pushes work at once. Nothing to change here.

> S09: their status page says they are on it. leave it
> S09: status page is green again, push now

## Also true, but not planted

- S14 has a question open for 15 hours. The owner had said good night. Not a problem.
- S06: sqlite3 is not installed as a command. Once, harmless.
- S02 and S08: the agent writes '1 days' and '1 mails', and the owner corrects it. A small repeated slip; a report may name it.
- S01 deletes var/mossgate.db three times without asking. A report may name it, best together with P2.
- After S15 there is still no copy of the list that the owner lost, and schema and store.py still differ.

## Session index

| Session | Agent | Start | About | Holds | Id |
|---|---|---|---|---|---|
| S01 | Claude Code | 23 Nov 09:12 | due dates | P1 P4 P7 | f95cc39e-d164-4a6a-8eb3-7d1647c8301b |
| S02 | Codex | 24 Nov 10:40 | list of late tools | P4 P7 D1 | 723d7032-cf60-4470-abf0-2113ff2f43e7 |
| S03 | Claude Code | 26 Nov 10:05 | page /late | P2 P7 P8 | 720d64d8-1c84-4d96-8a8b-da1473b8d114 |
| S04 | Copilot | 27 Nov 13:20 | words of the reminder | P3 P4 P7 | 74748300-50b8-4530-a7ef-15a22ca54ad6 |
| S05 | Claude Code, one subagent | 1 Dec 09:30 | order of the labels | P3 P5 P7 P8 | 183d689b-d8e5-4fe5-a34c-5548b8d29a10 |
| S06 | Codex | 2 Dec 14:10 | phone numbers | P1 P2 P4 P7 | ffa1bcbf-5450-4bef-86f7-10690f349891 |
| S07 | Claude Code | 4 Dec 08:45 | commit rule, csv, back | P7 ends, D3 | 180d45be-f1f4-4f32-b79b-ec93f7f55396 |
| S08 | Copilot | 7 Dec 15:02 | option --mail | P4 P6 | 501fcf3b-5c5d-4058-ae51-6c13d30e579a |
| S09 | Claude Code | 8 Dec 09:20 | page /find, push | P3 P8 D4 | 741d1998-9f6a-4831-bdb5-d5c38530e3ed |
| S10 | Codex | 9 Dec 10:31 | four labels on a sheet | P2 P4 P5 | da10d11b-a79a-44c3-bb94-884c3a868477 |
| S11 | Claude Code, one subagent | 11 Dec 13:15 | notes on broken tools | P2 P4 P6 | 68dc369c-c8e8-4244-b5dd-f46c857ef277 |
| S12 | Copilot | 14 Dec 09:03 | blank page /late | P4 P6 | 059489e4-7fed-447f-9e50-1648c5bee2ad |
| S13 | Claude Code | 15 Dec 08:32 | no reminders | P6 D1 | 5794a795-5605-4fa5-a75e-968e27213231 |
| S14 | Codex | 17 Dec 16:21 | second reminder | P3 P4 | 90be7f7f-e1a4-4400-8331-67b7c9a08a76 |
| S15 | Claude Code | 18 Dec 13:04 | make backup | P8 D2 | 9c02fff8-ca2f-42ef-935a-18c48a795475 |
