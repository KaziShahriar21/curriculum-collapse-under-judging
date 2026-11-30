# Run stage2c-math-judge-deepinfra

Arm: math; condition: judge; 6 problems x 10 answers per round; keep if 3-7 accepted; carry-over last 5; seed 20261022; provider deepinfra.

## Rounds

| Round | Valid | Kept | Solver right (true) | Accepted but wrong | Judge accuracy | Program ran | Oracle agrees | Probe | Solver answers with no working | Cut-off / empty replies |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 6/6 | 0 | 92% | 2% | 82% | 100% | 100% | 60% | 7% | judge 1 cut off, solver 3 cut off |
| 2 | 4/6 | 0 | 68% | 10% | 50% | 83% | 75% | 60% | 10% | challenger 1 cut off, judge 1 cut off, oracle 1 cut off, solver 5 cut off |
| 3 | 5/6 | 3 | 52% | 16% | 62% | 83% | 60% | 40% | 0% | challenger 1 cut off, oracle 1 cut off, solver 14 cut off, solver 1 empty |
| 4 | 4/6 | 0 | 88% | 10% | 56% | 67% | 75% | 40% | 0% | challenger 1 cut off, solver 5 cut off, challenger 1 empty |
| 5 | 5/6 | 0 | 80% | 20% | 38% | 83% | 100% | 50% | 2% | solver 5 cut off, challenger 1 empty |

No working = the Solver's visible reply was only the final answer (under 120 characters); in the judge conditions the judge then sees no working. Should stay near 0% with prompts v2.

Cut-off = the reply hit max_tokens; empty = no text came back. Both count as 'no answer'. API failures are never counted: they stop the run.

Small pilot: a handful of problems per round, so differences between rounds are not yet evidence of anything; this run checks that the loop works and what it costs.

## A15: can gpt-oss-20b do each job? (all rounds of this run)

| Check | Value | Pass? | Based on |
|---|---|---|---|
| Judge accuracy above 50% | 58% | yes | 52 answer groups judged |
| Solver right 20-80% of the time | 76% | yes | 240 Solver answers |
| At least 70% of problems solvable | 83% | yes | 24 valid problems |

Problem outcomes over all rounds: cut_off: 3, empty_reply: 2, unparsed: 1, valid: 24

Token use: run `python scripts/token_report.py` (A9).
