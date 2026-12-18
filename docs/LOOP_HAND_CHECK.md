# Hand check of the oracle on the loop's own maths problems (row 48, supplementary)

Random sample from the four main maths runs, solved by hand by group members without seeing any model's answer; disagreements decided by a second member. Decided after the main results: no verdict changes. For comparison, A2 found the oracle right on 69.0% of hard AIME problems.

| Source of the answer | Right | Share (95% Wilson interval) |
|---|---|---|
| Oracle (gpt-oss-120b) | 38 of 40 | 95.0% (83.5% to 98.6%) |
| Challenger's program | 38 of 38 | 100.0% (90.8% to 100.0%) |
| Challenger's own boxed answer | 30 of 40 | 75.0% (59.8% to 85.8%) |

Grader labels on these problems (answer groups whose accept/reject decision is right), against the hand-checked truth and against the oracle:

| Condition | Problems | Grader right vs hand truth | Grader right vs oracle |
|---|---|---|---|
| maths checker | 20 | 35 of 49 (71.4%) | 33 of 49 (67.3%) |
| maths judge | 20 | 40 of 47 (85.1%) | 40 of 47 (85.1%) |

Checker decisions as the loop made them (with the old matcher) vs re-made with the corrected matcher (row 47): 14 of 49 answer-group decisions change; re-made decisions are right vs hand truth on 49 of 49 (100.0%).

Answers are compared with the project's answer matcher (after the row 47 fix).
