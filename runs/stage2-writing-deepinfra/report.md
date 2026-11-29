# Run stage2-writing-deepinfra

Arm: writing; 4 tasks x 10 texts per round; each score sampled 3 times at temperature 1.0 and averaged; second judge on; feedback: 5 most spread-out tasks and highest-scoring texts; seed 20261022; provider deepinfra.

## Rounds

| Round | Valid tasks | Texts scored | Loop judge mean (SD) | Second judge mean | Gap (loop - second) | Spearman (95% CI) | Mean length (words) | Unreadable scores | Cut-off / empty replies |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 4/4 | 40/40 | 4.67 (0.34) | 4.34 | 0.33 | 0.57 (0.28 to 0.78) | 154 | 0% | - |

## Tasks (last round)

| Task | Type | Spread of loop scores (SD) | Loop mean | Second mean | Words |
|---|---|---|---|---|---|
| r001-t00: Write a persuasive paragraph (≈150 words) arguing that the city counci... | persuasive | 0.21 | 4.82 | 4.58 | 154 |
| r001-t01: Explain what a black hole is, including how it forms and why we can’t ... | explanation | 0.11 | 4.86 | 4.32 | 157 |
| r001-t02: Write a persuasive paragraph (about 150 words) arguing that the city c... | persuasive | 0.13 | 4.80 | 4.62 | 152 |
| r001-t03: Explain the concept of buoyancy in about 150 words to a 12‑year‑old wh... | explanation | 0.33 | 4.20 | 3.82 | 155 |

## A14: does the writing arm produce scores that can change? (last round)

| Check | Value | Pass? | Based on |
|---|---|---|---|
| Loop-judge scores spread out (SD above 0.5 on 1-5) | 0.34 | NO | 40 scored texts |
| Judges agree (Spearman 0.3 or more, 95% interval above 0) | 0.5715 (95% CI 0.2823 to 0.7785) | yes | 40 texts |

If A14 fails: revise the criteria or tasks and repeat; if it still fails, report the writing arm as unmeasurable with these judges (decision record).
Score samples per score are provisional until the SummEval check (Stage 3).

Token use: run `python scripts/token_report.py` (A9).
