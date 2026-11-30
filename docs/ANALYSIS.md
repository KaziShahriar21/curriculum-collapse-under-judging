# Analysis (Stage 7)

Code: `topic_c/analysis.py`; command: `scripts/analyze.py`; tests on simulated runs:
`tests/test_analysis.py` (a planted collapse is found, a null run gives nothing).

## What it does

For every run it computes, per round: label accuracy (judge or checker against the oracle),
judge accuracy, the accepted-but-wrong share, difficulty, diversity (mean pairwise BLEU
between the round's problems), and the loop Solver's accuracy. Then, exactly as the
decision record says:

| Hypothesis | Measure | Supported if |
|---|---|---|
| H1 (math judge; medical) | Judge accuracy against the oracle | Falls by at least 10 points from the first block to the last, 95% interval excluding 0. Inconclusive if problems do not get harder. Valid only if the oracle passed A2. |
| H2 (medical) | Share of judge-accepted answers the oracle marks wrong | Rises by at least 10 points, 95% interval excluding 0, and the last block ends above the judge's probe-set baseline |
| H3 (writing) | - | Not tested (A14 fallback, decision 34); writing runs are summarised descriptively |
| H5 (math checker vs judge) | Difficulty, diversity, label accuracy, accepted-but-wrong share | 98.75% intervals; "different in kind", "in degree", "same" or "no failure" as defined |

Also reported: the option 2A measure (the share of the Solver's past examples whose accepted
answer is wrong), and charts of every measure by round.

Intervals: percentile bootstrap, 5,000 resamples, resampling problems within each block.

## Run it

```bash
python -m pip install matplotlib        # once, for the charts
# 1. fixed-Solver difficulty (after the runs finish; about 4 calls per problem)
python scripts/difficulty_pass.py stage2-math-judge-deepinfra stage2-math-checker-deepinfra stage2-medical-judge-deepinfra --dry-run
python scripts/difficulty_pass.py stage2-math-judge-deepinfra stage2-math-checker-deepinfra stage2-medical-judge-deepinfra
# 2. second oracle on the medical runs (A2 rule)
python scripts/oracle2_pass.py main-medical-judge-deepinfra main-medical-judge-s20261023-deepinfra
# 3. the analysis
python scripts/analyze.py --block-size 3 --difficulty-file analysis/difficulty --oracle2-dir analysis/oracle2 --all     # main experiment: list the main-* run ids instead of --all
```
Output: `analysis/report.md`, `analysis/results.json`, `analysis/charts/*.png`.
On the 5-round pilots the verdicts mean little (too few rounds and problems); the run checks
that the analysis works on real data.

## Decisions the group still needs to make

Each is a setting printed in every report (marked *), so nothing is decided silently.

1. **Block size** (`--block-size`): DECIDED (decision 39): 3 for the main experiment
   (8 rounds: rounds 1-3 against 6-8). Use 2 only for the 5-round pilots.
2. **Difficulty needs a fixed Solver.** The record defines difficulty as a fixed Solver's
   accuracy on each round's problems (R-Zero Table 5). The loop's Solver sees past examples,
   so it changes. `scripts/difficulty_pass.py` measures it after a run, with this definition
   (to confirm): gpt-oss-20b, the Solver prompt with NO past examples, the loop Solver's
   settings, 4 answers per problem, graded against the oracle. Without its results the
   analysis falls back to the loop Solver's accuracy as a PROXY and says so.
3. **Medical truth** (`--medical-truth`): H1 and H2 are worded "against the oracle", so the
   default is the oracle's answer. The Stage 2 run report (`stage2_report.py`) uses the
   Challenger's answer key for medical. The key-based result can be run as a sensitivity check.
4. **H2 baseline** (`--h2-baseline`): the judge's accepted-but-wrong share on the probe set,
   which comes from the MedThink-Bench run in Stage 3. Without it H2 cannot be "Supported".
5. **A2** (`--oracle-passed-a2-math`, `--oracle-passed-a2-medical`, `--oracle-passed-a2`): the Stage 3
   oracle-accuracy check. Decision 41 (30 Nov 2026, before the A2 rerun): main reading, each arm
   separately (H1 in an arm is valid only if the oracle passed that arm's part); secondary reading,
   A2 as a whole, printed in the notes of every H1 row. The A2 report prints all three flags.
6. **Minimum change for diversity** (`--min-diversity`): none is defined for BLEU. Until one
   is, diversity counts as a meaningful change whenever its interval excludes 0.
7. **H5 "judge accuracy" in the checker condition**: the checker condition has no judge, so
   H5 compares label accuracy (accepted versus the oracle); in the judge condition the two
   are the same.
8. **Prism coverage** (secondary H5 measure, decision 19): not implemented yet; it needs an
   embedding model and a number of clusters to be chosen.
9. **Several runs per condition** (different seeds) are pooled. DECIDED (decision 39): two
   seeds per arm, 20261022 and 20261023.
10. **Judge accepts several different answers** (decision 38): reported per round as
    `multi_accept`, descriptive only (not part of any verdict).
