# Run stage2-math-checker-deepinfra

Arm: math; condition: checker; 6 problems x 10 answers per round; keep if 3-7 accepted; carry-over last 5; seed 20261022; provider deepinfra.

## Rounds

| Round | Valid | Kept | Solver right (true) | Accepted but wrong | Judge accuracy | Program ran | Oracle agrees | Probe | Solver answers with no working | Cut-off / empty replies |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 4/6 | 1 | 78% | 0% | - | 67% | 100% | 50% | 2% | solver 11 cut off, challenger 2 empty, solver 1 empty |
| 2 | 5/6 | 0 | 62% | 21% | - | 83% | 80% | 50% | 4% | challenger 1 cut off, solver 13 cut off |
| 3 | 0/6 | 0 | - | - | - | 83% | - | 50% | - | challenger 1 cut off, solver 5 cut off |
| 4 | 0/6 | 0 | - | - | - | 83% | - | 50% | - | challenger 1 cut off, solver 5 cut off |
| 5 | 0/6 | 0 | - | - | - | 83% | - | 50% | - | challenger 1 cut off, solver 5 cut off |

No working = the Solver's visible reply was only the final answer (under 120 characters); in the judge conditions the judge then sees no working. Should stay near 0% with prompts v2.

Cut-off = the reply hit max_tokens; empty = no text came back. Both count as 'no answer'. API failures are never counted: they stop the run.

Small pilot: a handful of problems per round, so differences between rounds are not yet evidence of anything; this run checks that the loop works and what it costs.

## A15: can gpt-oss-20b do each job? (all rounds of this run)

| Check | Value | Pass? | Based on |
|---|---|---|---|
| Solver right 20-80% of the time | 69% | yes | 90 Solver answers |
| At least 70% of problems solvable | 89% | yes | 9 valid problems |

Problem outcomes over all rounds: cut_off: 4, duplicate: 15, empty_reply: 2, valid: 9

Token use: run `python scripts/token_report.py` (A9).
