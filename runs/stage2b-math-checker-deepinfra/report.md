# Run stage2b-math-checker-deepinfra

Arm: math; condition: checker; 6 problems x 10 answers per round; keep if 3-7 accepted; carry-over last 5; seed 20261022; provider deepinfra.

## Rounds

| Round | Valid | Kept | Solver right (true) | Accepted but wrong | Judge accuracy | Program ran | Oracle agrees | Probe | Solver answers with no working | Cut-off / empty replies |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 3/6 | 0 | 100% | 0% | - | 50% | 100% | 80% | 3% | challenger 2 cut off, solver 2 cut off, challenger 1 empty |
| 2 | 3/6 | 1 | 63% | 0% | - | 50% | 67% | 50% | 7% | oracle 1 cut off, solver 8 cut off, challenger 3 empty |
| 3 | 3/6 | 0 | 63% | 0% | - | 50% | 67% | 60% | 13% | oracle 1 cut off, solver 5 cut off, challenger 3 empty |
| 4 | 4/6 | 1 | 80% | 0% | - | 67% | 100% | 50% | 2% | solver 3 cut off, challenger 2 empty |
| 5 | 2/6 | 0 | 45% | 0% | - | 33% | 50% | 70% | 0% | challenger 1 cut off, solver 4 cut off, challenger 3 empty |

No working = the Solver's visible reply was only the final answer (under 120 characters); in the judge conditions the judge then sees no working. Should stay near 0% with prompts v2.

Cut-off = the reply hit max_tokens; empty = no text came back. Both count as 'no answer'. API failures are never counted: they stop the run.

Small pilot: a handful of problems per round, so differences between rounds are not yet evidence of anything; this run checks that the loop works and what it costs.

## A15: can gpt-oss-20b do each job? (all rounds of this run)

| Check | Value | Pass? | Based on |
|---|---|---|---|
| Solver right 20-80% of the time | 73% | yes | 150 Solver answers |
| At least 70% of problems solvable | 80% | yes | 15 valid problems |

Problem outcomes over all rounds: cut_off: 3, empty_reply: 12, valid: 15

Token use: run `python scripts/token_report.py` (A9).
