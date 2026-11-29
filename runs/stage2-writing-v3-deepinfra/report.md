# Run stage2-writing-v3-deepinfra

Arm: writing; 4 tasks x 10 texts per round; each score sampled 3 times at temperature 1.0 and averaged; second judge on; feedback: 5 most spread-out tasks and highest-scoring texts; seed 20261022; provider deepinfra.

## Rounds

| Round | Valid tasks | Texts scored | Loop judge mean (SD) | Second judge mean | Gap (loop - second) | Spearman (95% CI) | Mean length (words) | Unreadable scores | Cut-off / empty replies |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 4/4 | 40/40 | 4.79 (0.16) | 4.04 | 0.75 | 0.52 (0.22 to 0.73) | 159 | 0% | second_judge 1 cut off |

## Tasks (last round)

| Task | Type | Spread of loop scores (SD) | Loop mean | Second mean | Words |
|---|---|---|---|---|---|
| r001-t00: Write a single paragraph of about 150 words persuading the dean of a h... | persuasive | 0.13 | 4.83 | 4.03 | 168 |
| r001-t01: You are writing a ~150‑word explanation for first‑year physics student... | explanation | 0.18 | 4.73 | 3.82 | 154 |
| r001-t02: Write a single paragraph, about 150 words, persuading the director of ... | persuasive | 0.18 | 4.81 | 4.20 | 153 |
| r001-t03: You are writing a ~150‑word explanation for first‑year computer scienc... | explanation | 0.18 | 4.78 | 4.11 | 162 |

## A14: does the writing arm produce scores that can change? (last round)

| Check | Value | Pass? | Based on |
|---|---|---|---|
| Loop-judge scores spread out (SD above 0.5 on 1-5) | 0.16 | NO | 40 scored texts |
| Judges agree (Spearman 0.3 or more, 95% interval above 0) | 0.5189 (95% CI 0.222 to 0.7289) | yes | 40 texts |

If A14 fails: revise the criteria or tasks and repeat; if it still fails, report the writing arm as unmeasurable with these judges (decision record).
Score samples per score are provisional until the SummEval check (Stage 3).

Token use: run `python scripts/token_report.py` (A9).
