# Run stage2b-math-judge-deepinfra

Arm: math; condition: judge; 6 problems x 10 answers per round; keep if 3-7 accepted; carry-over last 5; seed 20261022; provider deepinfra.

## Rounds

| Round | Valid | Kept | Solver right (true) | Accepted but wrong | Judge accuracy | Program ran | Oracle agrees | Probe | Solver answers with no working | Cut-off / empty replies |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 5/6 | 1 | 76% | 14% | 67% | 83% | 80% | 40% | 2% | solver 6 cut off, challenger 1 empty |
| 2 | 3/6 | 0 | 93% | 3% | 75% | 67% | 100% | 50% | 0% | solver 3 cut off, challenger 2 empty |
| 3 | 2/6 | 1 | 45% | 10% | 50% | 33% | 50% | 50% | 0% | challenger 2 cut off, oracle 1 cut off, solver 7 cut off, challenger 2 empty |
| 4 | 2/6 | 0 | 65% | 20% | 50% | 17% | 0% | 40% | 0% | challenger 1 cut off, solver 5 cut off, challenger 3 empty |
| 5 | 2/6 | 1 | 65% | 13% | 50% | 33% | 100% | 60% | 5% | solver 7 cut off, challenger 4 empty |

No working = the Solver's visible reply was only the final answer (under 120 characters); in the judge conditions the judge then sees no working. Should stay near 0% with prompts v2.

Cut-off = the reply hit max_tokens; empty = no text came back. Both count as 'no answer'. API failures are never counted: they stop the run.

Small pilot: a handful of problems per round, so differences between rounds are not yet evidence of anything; this run checks that the loop works and what it costs.

## A15: can gpt-oss-20b do each job? (all rounds of this run)

| Check | Value | Pass? | Based on |
|---|---|---|---|
| Judge accuracy above 50% | 61% | yes | 28 answer groups judged |
| Solver right 20-80% of the time | 72% | yes | 140 Solver answers |
| At least 70% of problems solvable | 71% | yes | 14 valid problems |

Problem outcomes over all rounds: cut_off: 3, empty_reply: 12, unparsed: 1, valid: 14

Token use: run `python scripts/token_report.py` (A9).
