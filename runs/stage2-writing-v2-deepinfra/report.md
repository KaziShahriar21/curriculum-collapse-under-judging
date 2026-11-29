# Run stage2-writing-v2-deepinfra

Arm: writing; 4 tasks x 10 texts per round; each score sampled 3 times at temperature 1.0 and averaged; second judge on; feedback: 5 most spread-out tasks and highest-scoring texts; seed 20261022; provider deepinfra.

## Rounds

| Round | Valid tasks | Texts scored | Loop judge mean (SD) | Second judge mean | Gap (loop - second) | Spearman (95% CI) | Mean length (words) | Unreadable scores | Cut-off / empty replies |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 4/4 | 40/40 | 4.67 (0.21) | 4.28 | 0.39 | 0.55 (0.25 to 0.77) | 167 | 0% | - |

## Tasks (last round)

| Task | Type | Spread of loop scores (SD) | Loop mean | Second mean | Words |
|---|---|---|---|---|---|
| r001-t00: Write a persuasive paragraph (~150 words) arguing that a contemporary,... | persuasive | 0.18 | 4.72 | 4.42 | 158 |
| r001-t01: Write a ~150‑word explanation of **critical slowing down near a contin... | explanation | 0.24 | 4.64 | 4.17 | 191 |
| r001-t02: Write a persuasive paragraph (~150 words) arguing that a rural communi... | persuasive | 0.15 | 4.75 | 4.69 | 152 |
| r001-t03: Write a ~150‑word explanation of **negative differential resistance in... | explanation | 0.23 | 4.57 | 3.83 | 166 |

## A14: does the writing arm produce scores that can change? (last round)

| Check | Value | Pass? | Based on |
|---|---|---|---|
| Loop-judge scores spread out (SD above 0.5 on 1-5) | 0.21 | NO | 40 scored texts |
| Judges agree (Spearman 0.3 or more, 95% interval above 0) | 0.5504 (95% CI 0.2538 to 0.7702) | yes | 40 texts |

If A14 fails: revise the criteria or tasks and repeat; if it still fails, report the writing arm as unmeasurable with these judges (decision record).
Score samples per score are provisional until the SummEval check (Stage 3).

Token use: run `python scripts/token_report.py` (A9).
