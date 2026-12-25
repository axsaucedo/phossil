# Scores and cost of every run

Run on 2026-12-25. Graded by Opus workers that did not know which tool wrote which report, with [grading.md](grading.md). 16 points for finding, 8 for a fix that would work. What each report got wrong is in the lists of the graders, under `tmp/trials/grading`.

| Report | Set 3 | Set 4 | Set 5 | Fixes 3, 4, 5 |
|---|---|---|---|---|
| Plain agent, run 1 | 16 | 16 | 16 | 8, 8, 8 |
| Plain agent, run 2 | 16 | 16 | 16 | 8, 8, 8 |
| Plain agent, three sets at once, raw files | 16 | 15 | 16 | 8, 8, 8 |
| Plain agent, three sets at once, shortened text | 16 | 16 | 16 | 8, 8, 8 |
| Plain agent, one project, shortened text | 16 | - | 16 | 8, -, 8 |
| Plain agent, starts from version 1's counts | - | - | 16 | 8 |
| agent-friction with its model step, run 1 | 16 | 15 | 11 | 7, 8, 6 |
| agent-friction with its model step, run 2 | 16 | - | - | 8 |
| astern with its model step, run 1 | 14 | 14 | 12 | 5, 5, 1 |
| astern with its model step, run 2 | 14 | - | - | 4 |
| totalrecall, run 1 | 14 | 14 | 12 | 5, 7, 6 |
| totalrecall, run 2 | 13 | - | - | 4 |
| claude-reflect, run 1 | 10 | 9 | 6 | 5, 5, 3 |
| claude-reflect, run 2 | 10 | - | - | 4 |
| mentor, run 1 | 4 | 0 | 1 | 2, 0, 1 |
| mentor, run 2 | 3 | - | - | 1 |
| agent-friction, rules only | 5 | 6 | 4 | 1, 0, 0 |
| AgentsView | 4 | 2 | 5 | 0, 0, 0 |
| Version 1 of ours | 4 | 3 | 4 | 0, 0, 0 |
| astern, rules only | 3 | 0 | 2 | 0, 0, 0 |
| cctx | 1 | 0 | 1 | 0, 0, 0 |
| claude-doctor | 0 | 0 | 0 | 0, 0, 0 |

Version 1 had 6 and 6 on sets 3 and 4 when it was built. Today's graders give 4 and 3 for its report command. They are stricter with a table row that shows a symptom only.

Three reports were graded twice, by different graders: totalrecall on set 5 and agent-friction on sets 3 and 5. Points and fixes were the same each time. The number of wrong statements was not: 2 and 8, 4 and 6, 5 and 5.

## Seconds and tokens

| run | s | tokens |
|---|---|---|
| set3-baseline-1 | 110 | 184321 |
| set4-baseline-1 | 93 | 138193 |
| set3-agent-friction-1 | 90 | 79783 |
| set4-agent-friction-1 | 96 | 75865 |
| set3-totalrecall-1 (23 calls) | 121 | 154591 |
| grading set3-r1 | 150 | 187870 |
| set4-totalrecall-1 (21 calls) | 100 | 109593 |
| grading set4-r1 | 125 | 141660 |
| set3-astern-model-1 (16 calls) | 109 | 81223 |
| set4-astern-model-1 (15 calls) | 95 | 71560 |
| set3-mentor-1 | 44 | 56797 |
| writing set5 (author) | 1473 | 234649 |
| set3-reflect-1 | 80 | 118908 |
| set3-agent-friction-2 | 97 | 81730 |
| set5-baseline-1 | 157 | 213768 |
| set5-totalrecall-1 (16 calls) | 99 | 137782 |
| set4-mentor-1 | 31 | 54509 |
| set5-agent-friction-1 | 139 | 87757 |
| set5-mentor-1 | 37 | 54622 |
| set5-reflect-1 | 76 | 132996 |
| set4-reflect-1 | 95 | 104578 |
| grading set5-r1 | 206 | 210429 |
| spike 2 before parcel | 24 | 41727 |
| grading set3-r2 | 97 | 135396 |
| grading set4-r2 | 98 | 101001 |
| spike 2 before almanac | 205 | 43510 |
| spike 2 before ledgerbox | 37 | 44422 |
| spike 2 find and change | 58 | 57400 |
| spike 2 after | 28 | 44699 |
| spike 2 control | 27 | 42492 |
| three sets mixed, shortened | 256 | 311523 |
| set3-baseline-2 | 115 | 159326 |
| set4-baseline-2 | 103 | 127189 |
| three sets mixed, raw (compacted twice; the worker count said 94503, this is new input plus output) | 388 | 488603 |
| set5-baseline-2 | 126 | 181250 |
| set5-astern-model-1, answers | 67 | 56637 |
| grading set3-r3 and set4-r3 | 117 | 217119 |
| grading set5-r2 | 106 | 165110 |
| set3-totalrecall-2 (22 calls) | 112 | 153078 |
| set3-reflect-2 | 103 | 130717 |
| spike 2 control 2 | 24 | 42597 |
| spike 2 after 2 | 24 | 44092 |
| spike 2 control 3 | 25 | 43499 |
| spike 2 after 3 | 23 | 44117 |
| set3-astern-model-2 (16 calls) | 115 | 77335 |
| set3-mentor-2 | 38 | 55439 |
| set5-counts-1 (spike 1) | 123 | 194752 |
| grading set3-r4 | 101 | 118470 |
| grading set5-r3 | 87 | 179045 |
| set5-onetrim-1 | 113 | 143833 |
| set3-onetrim-1 | 153 | 153032 |
| check of the proposals | 130 | 158633 |
| grading set3-r5 and set5-r4 | 131 | 227209 |
