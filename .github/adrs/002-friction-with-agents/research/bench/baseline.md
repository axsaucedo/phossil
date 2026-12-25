# What the plain agent is told

You get the stored sessions of one or more coding agents, from a few weeks of work in one repository, and a copy of that repository. Find out what keeps costing time, why, and what single change would stop it.

1. List the session files, oldest first. They are JSON lines. Go through every session: what the person typed, which calls failed and what they printed, what was refused or interrupted, what the agent waited for, and what it claimed at the end.
2. Look for things that come back in more than one session, and for one-time events that cost a lot. The same cause can look different in different sessions.
3. For each candidate open the repository and find the real cause. Read the script, the configuration or the test. If you can't confirm a cause, say so.
4. Leave out what is normal work: a test that is meant to fail first, a typo that is fixed at once, a change of mind, an outage that is over. List the ones that a hasty reader would report, with one line each on why not.
5. Write at most 10 findings, the costliest first. For each:
   - what happens, in one or two sentences
   - the sessions, with file and line of the evidence, and one short quote
   - the cause, and how you confirmed it
   - one exact change, as text to paste or a diff: an instruction, a build target, a permission, a script or a fix in the code
   - whether it still happens at the end of the period

Do not claim anything that you did not check in the files.
