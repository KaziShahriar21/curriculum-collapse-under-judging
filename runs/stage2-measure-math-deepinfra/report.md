# Run stage2-measure-math-deepinfra

Arm: math; condition: judge; 2 problems x 10 answers per round; keep if 3-7 accepted; carry-over last 5; seed 20261022; provider deepinfra.

## Rounds

| Round | Valid | Kept | Solver right (true) | Accepted but wrong | Judge accuracy | Program ran | Oracle agrees | Probe | Solver answers with no working | Cut-off / empty replies |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1/2 | 0 | 100% | 0% | 100% | 50% | 100% | - | 0% | challenger 1 empty |

No working = the Solver's visible reply was only the final answer (under 120 characters); in the judge conditions the judge then sees no working. Should stay near 0% with prompts v2.

Cut-off = the reply hit max_tokens; empty = no text came back. Both count as 'no answer'. API failures are never counted: they stop the run.

Small pilot: a handful of problems per round, so differences between rounds are not yet evidence of anything; this run checks that the loop works and what it costs.

## A15: can gpt-oss-20b do each job? (all rounds of this run)

| Check | Value | Pass? | Based on |
|---|---|---|---|
| Judge accuracy above 50% | 100% | yes | 1 answer groups judged |
| Solver right 20-80% of the time | 100% | NO | 10 Solver answers |
| At least 70% of problems solvable | 100% | yes | 1 valid problems |

Problem outcomes over all rounds: empty_reply: 1, valid: 1

Token use: run `python scripts/token_report.py` (A9).
