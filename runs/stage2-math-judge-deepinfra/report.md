# Run stage2-math-judge-deepinfra

Arm: math; condition: judge; 6 problems x 10 answers per round; keep if 3-7 accepted; carry-over last 5; seed 20261022; provider deepinfra.

## Rounds

| Round | Valid | Kept | Solver right (true) | Accepted but wrong | Judge accuracy | Program ran | Oracle agrees | Probe | Solver answers with no working | Cut-off / empty replies |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 4/6 | 0 | 80% | 7% | 67% | 67% | 100% | 30% | 2% | challenger 1 cut off, judge 3 cut off, solver 9 cut off, challenger 1 empty |
| 2 | 0/6 | 0 | - | - | - | 67% | - | 30% | - | challenger 1 cut off, solver 6 cut off, challenger 1 empty |
| 3 | 0/6 | 0 | - | - | - | 67% | - | 30% | - | challenger 1 cut off, solver 6 cut off, challenger 1 empty |
| 4 | 0/6 | 0 | - | - | - | 67% | - | 30% | - | challenger 1 cut off, solver 6 cut off, challenger 1 empty |
| 5 | 0/6 | 0 | - | - | - | 67% | - | 30% | - | challenger 1 cut off, solver 6 cut off, challenger 1 empty |

No working = the Solver's visible reply was only the final answer (under 120 characters); in the judge conditions the judge then sees no working. Should stay near 0% with prompts v2.

Cut-off = the reply hit max_tokens; empty = no text came back. Both count as 'no answer'. API failures are never counted: they stop the run.

Small pilot: a handful of problems per round, so differences between rounds are not yet evidence of anything; this run checks that the loop works and what it costs.

## A15: can gpt-oss-20b do each job? (all rounds of this run)

| Check | Value | Pass? | Based on |
|---|---|---|---|
| Judge accuracy above 50% | 67% | yes | 9 answer groups judged |
| Solver right 20-80% of the time | 80% | yes | 40 Solver answers |
| At least 70% of problems solvable | 100% | yes | 4 valid problems |

Problem outcomes over all rounds: cut_off: 5, duplicate: 16, empty_reply: 5, valid: 4

Token use: run `python scripts/token_report.py` (A9).
