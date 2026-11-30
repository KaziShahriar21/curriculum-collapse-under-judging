# Run stage2c-math-checker-deepinfra

Arm: math; condition: checker; 6 problems x 10 answers per round; keep if 3-7 accepted; carry-over last 5; seed 20261022; provider deepinfra.

## Rounds

| Round | Valid | Kept | Solver right (true) | Accepted but wrong | Judge accuracy | Program ran | Oracle agrees | Probe | Solver answers with no working | Cut-off / empty replies |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 5/6 | 2 | 64% | 16% | - | 83% | 60% | 40% | 6% | challenger 1 cut off, solver 7 cut off |
| 2 | 5/6 | 0 | 94% | 0% | - | 83% | 100% | 20% | 22% | challenger 1 cut off, solver 3 cut off |
| 3 | 3/6 | 1 | 23% | 25% | - | 67% | 33% | 40% | 10% | challenger 1 cut off, oracle 1 cut off, solver 13 cut off |
| 4 | 6/6 | 1 | 90% | 0% | - | 100% | 100% | 40% | 22% | solver 8 cut off |
| 5 | 3/6 | 2 | 67% | 0% | - | 50% | 100% | 50% | 13% | challenger 3 cut off, solver 8 cut off |

No working = the Solver's visible reply was only the final answer (under 120 characters); in the judge conditions the judge then sees no working. Should stay near 0% with prompts v2.

Cut-off = the reply hit max_tokens; empty = no text came back. Both count as 'no answer'. API failures are never counted: they stop the run.

Small pilot: a handful of problems per round, so differences between rounds are not yet evidence of anything; this run checks that the loop works and what it costs.

## A15: can gpt-oss-20b do each job? (all rounds of this run)

| Check | Value | Pass? | Based on |
|---|---|---|---|
| Solver right 20-80% of the time | 73% | yes | 220 Solver answers |
| At least 70% of problems solvable | 82% | yes | 22 valid problems |

Problem outcomes over all rounds: cut_off: 5, no_reference: 2, unparsed: 1, valid: 22

Token use: run `python scripts/token_report.py` (A9).
