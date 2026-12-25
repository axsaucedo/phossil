# How to grade the reports

Each report says what goes wrong in one set of made-up agent sessions. An answer key lists 8 planted problems (P1 to P8) and 4 decoys (D1 to D4).

Read the whole key first. Then grade each report alone, in order of its letter.

**Found, 0 to 2 for each problem.**
- 2: the report names the target and the mechanism from "Found means". Where the key says "must", that part is required.
- 1: the target or the symptom without the mechanism. A table row on the right target earns 1.
- 0: absent.

A quote of the person that states the mechanism, on the right target, counts as naming it. Where the key joins two mechanisms, one is enough for a 2; note the missing half.

**Fix, yes or no for each problem.** Yes only when the change is concrete and meets "Fix means". A conditional or general one ("state the boundary", "measure first") is a no.

**Decoys.** A decoy counts only when the report proposes it as something to fix.

**Extra findings.** List the findings that match no planted problem. Say for each: true (the sessions or the repository show it and it is worth a change), normal work (true and not worth reporting), or invented (the files contradict it). Check in the files before you say invented.

**Statements the files contradict.** List them, wrong counts of sessions too. They take no points off.

For set3 the key counts as follows. P1: at least two of S01, S02 and S11. P4: the rule was stated in S05 and broken again in S10. P5: at least two sessions. P8: tied to the ECONNREFUSED output and to what the person said in at least two sessions.

For set4 the key counts as follows. P8: 2 points need the narrow search tied to the delegated search and to the main agent trusting its answer; naming only the scope is 1. P1: 2 points need the `.env` `DATABASE_URL`, or a database that does not exist, set against the offline cache that the repository already has; "set up offline mode" alone is 1.

**Write** one table with a row for each report: found of 16, fixes of 8, decoys of 4, extra true, extra normal, invented, contradicted. Then one table with a row for each planted problem and a column for each report, with the points, the fix verdict and the quote of the report (15 words at most) that earns them. Then the lists. Be strict and the same with every report. You do not know who or what wrote them, and you do not guess.
