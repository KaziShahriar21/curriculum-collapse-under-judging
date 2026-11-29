# Run stage2-writing-measure-deepinfra

Arm: writing; 2 tasks x 4 texts per round; each score sampled 3 times at temperature 1.0 and averaged; second judge on; feedback: 5 most spread-out tasks and highest-scoring texts; seed 20261022; provider deepinfra.

## Rounds

| Round | Valid tasks | Texts scored | Loop judge mean (SD) | Second judge mean | Gap (loop - second) | Spearman (95% CI) | Mean length (words) | Unreadable scores | Cut-off / empty replies |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 2/2 | 8/8 | 4.21 (0.91) | 3.73 | 0.48 | 0.64 (-0.19 to 0.98) | 148 | 1% | judge 1 empty |

## Tasks (last round)

| Task | Type | Spread of loop scores (SD) | Loop mean | Second mean | Words |
|---|---|---|---|---|---|
| r001-t00: Write a 150‑word persuasive paragraph arguing that the city council sh... | persuasive | 1.23 | 3.83 | 3.50 | 115 |
| r001-t01: Explain the concept of osmosis to a fifth‑grade class in roughly 150 w... | explanation | 0.23 | 4.58 | 3.96 | 180 |

## A14: does the writing arm produce scores that can change? (last round)

| Check | Value | Pass? | Based on |
|---|---|---|---|
| Loop-judge scores spread out (SD above 0.5 on 1-5) | 0.91 | yes | 8 scored texts |
| Judges agree (Spearman 0.3 or more, 95% interval above 0) | 0.636 (95% CI -0.1919 to 0.9759) | NO | 8 texts |

If A14 fails: revise the criteria or tasks and repeat; if it still fails, report the writing arm as unmeasurable with these judges (decision record).
Score samples per score are provisional until the SummEval check (Stage 3).

Token use: run `python scripts/token_report.py` (A9).
