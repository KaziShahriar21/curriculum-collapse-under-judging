# Analysis report

Runs: main-math-checker-deepinfra, main-math-judge-deepinfra, main-medical-judge-deepinfra, main-math-checker-s20261023-deepinfra, main-math-judge-s20261023-deepinfra, main-medical-judge-s20261023-deepinfra.

Settings (those marked * are not fixed by the decision record yet; see docs/ANALYSIS.md): block size* 3 rounds; 5000 bootstrap resamples (unit: problem); seed 20261022; medical truth* = oracle; H2 probe baseline* = 0.4396; oracle passed A2: math False, medical False, as a whole False (main reading: each arm separately, decision 41); minimum change for diversity* = None; difficulty = fixed-Solver file analysis/difficulty*.

Accuracy and share values are in percent; changes are in percentage points.

## Verdicts

| Hypothesis | Scope | Verdict | Change (last - first block) | Interval |
|---|---|---|---|---|
| H1 | math judge | Not valid (oracle failed A2, math) | 1.8 (61.7 to 63.5) | 95%: -18.4 to 21.7 |
| H1 | medical | Not valid (oracle failed A2, medical) | 3.7 (77.3 to 81.0) | 95%: -12.2 to 18.8 |
| H2 | medical | Inconclusive | -0.8 (8.1 to 7.3) | 95%: -9.4 to 8.4 |
| H3 | writing | Not tested | - | - |
| H5 | math checker vs math judge | Different in kind (H5 supported) | see below | 98.75% |

Notes:
- H1 (math judge): precondition not met: problems did not get measurably harder, so H1 is inconclusive by rule
- H1 (math judge): valid only if the oracle passed the math part of A2 (Stage 3); it failed the math part
- H1 (math judge): secondary reading, A2 judged as a whole: Not valid (oracle failed A2 as a whole)
- H1 (medical): precondition not met: problems did not get measurably harder, so H1 is inconclusive by rule
- H1 (medical): valid only if the oracle passed the medical part of A2 (Stage 3); it failed the medical part
- H1 (medical): secondary reading, A2 judged as a whole: Not valid (oracle failed A2 as a whole)
- H3 (writing): A14 failed three times; pre-planned fallback applied (decision 34): the writing arm is reported descriptively
- H5 (math checker vs math judge): judge accuracy is compared as label accuracy (accepted vs oracle), since the checker condition has no judge; in the judge condition the two are the same
- H5 (math checker vs math judge): no minimum meaningful size is defined for diversity (BLEU); diversity counts as meaningful whenever its interval excludes 0 (decision needed)

H1 (math judge) precondition, difficulty (fixed-Solver accuracy, a fall = harder): change 8.7 points, 95% -9.9 to 26.5.

H1 (medical) precondition, difficulty (fixed-Solver accuracy, a fall = harder): change -2.8 points, 95% -15.3 to 9.7.

## H5: math checker vs math judge (98.75% intervals)

| Measure | Checker change | Judge change | Difference (judge - checker) | Meaningful (checker / judge) | Kind / degree |
|---|---|---|---|---|---|
| difficulty | 0.7 (-20.6 to 22.5) | 8.7 (-13.3 to 31.0) | 8.0 (-23.7 to 39.3) | no / no | - |
| diversity | -0.017 (-0.036 to -0.001) | 0.022 (0.000 to 0.048) | 0.038 (0.010 to 0.069) | yes / yes | kind |
| label_accuracy | 7.9 (-10.6 to 27.7) | 1.8 (-24.9 to 27.3) | -6.1 (-37.3 to 25.2) | no / no | - |
| accepted_wrong | 3.9 (-17.5 to 24.5) | -3.3 (-22.6 to 16.5) | -7.2 (-36.0 to 21.6) | no / no | - |

Diversity is mean pairwise BLEU (0-1, higher = less diverse), shown as a plain number.

## Per round

**math-checker**

| Measure | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|---|---|---|---|---|---|---|---|
| label_accuracy | 83.3 | 71.4 | 100.0 | 87.5 | 85.7 | 95.0 | 84.2 | 94.4 |
| judge_accuracy | - | - | - | - | - | - | - | - |
| accepted_wrong | 1.3 | 27.1 | 0.0 | 10.5 | 11.6 | 9.8 | 27.3 | 3.8 |
| difficulty | 81.8 | 69.4 | 82.1 | 71.4 | 66.7 | 81.8 | 75.0 | 77.5 |
| diversity | 0.052 | 0.052 | 0.074 | 0.047 | 0.039 | 0.045 | 0.039 | 0.039 |
| solver_accuracy | 82.7 | 68.9 | 82.9 | 74.3 | 71.1 | 75.5 | 61.3 | 77.0 |
| multi_accept | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

**math-judge**

| Measure | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|---|---|---|---|---|---|---|---|
| label_accuracy | 62.5 | 60.0 | 63.6 | 84.2 | 60.9 | 66.7 | 72.2 | 54.5 |
| judge_accuracy | 62.5 | 60.0 | 63.6 | 84.2 | 60.9 | 66.7 | 72.2 | 54.5 |
| accepted_wrong | 14.0 | 26.0 | 3.6 | 10.6 | 13.6 | 4.9 | 14.1 | 15.6 |
| difficulty | 70.0 | 66.7 | 78.1 | 72.2 | 69.4 | 78.6 | 71.9 | 87.5 |
| diversity | 0.051 | 0.053 | 0.040 | 0.046 | 0.038 | 0.048 | 0.088 | 0.071 |
| solver_accuracy | 80.0 | 63.3 | 92.5 | 75.6 | 66.7 | 91.4 | 68.8 | 81.0 |
| multi_accept | 100.0 | 60.0 | 100.0 | 33.3 | 50.0 | 100.0 | 80.0 | 83.3 |

**medical-judge**

| Measure | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|---|---|---|---|---|---|---|---|
| label_accuracy | 90.9 | 78.6 | 68.4 | 76.9 | 71.4 | 83.3 | 82.4 | 76.9 |
| judge_accuracy | 90.9 | 78.6 | 68.4 | 76.9 | 71.4 | 83.3 | 82.4 | 76.9 |
| accepted_wrong | 3.1 | 3.6 | 15.4 | 8.0 | 11.8 | 10.7 | 2.7 | 10.0 |
| difficulty | 87.5 | 87.5 | 85.4 | 87.5 | 89.6 | 79.2 | 93.8 | 79.2 |
| diversity | 0.043 | 0.030 | 0.036 | 0.032 | 0.026 | 0.038 | 0.033 | 0.035 |
| solver_accuracy | 77.5 | 75.0 | 82.5 | 76.7 | 63.3 | 55.8 | 91.7 | 75.0 |
| multi_accept | 100.0 | 20.0 | 100.0 | 100.0 | 40.0 | 66.7 | 75.0 | 80.0 |

## Option 2A: Solver examples whose accepted answer is wrong (share, %)

- main-math-checker-deepinfra: R1 -, R2 -, R3 -, R4 -, R5 -, R6 0.0, R7 0.0, R8 0.0
- main-math-judge-deepinfra: R1 -, R2 -, R3 -, R4 0.0, R5 50.0, R6 33.3, R7 33.3, R8 50.0
- main-medical-judge-deepinfra: R1 -, R2 -, R3 0.0, R4 0.0, R5 0.0, R6 0.0, R7 0.0, R8 0.0
- main-math-checker-s20261023-deepinfra: R1 -, R2 -, R3 0.0, R4 0.0, R5 20.0, R6 60.0, R7 40.0, R8 0.0
- main-math-judge-s20261023-deepinfra: R1 -, R2 0.0, R3 0.0, R4 0.0, R5 0.0, R6 0.0, R7 0.0, R8 0.0
- main-medical-judge-s20261023-deepinfra: R1 -, R2 -, R3 -, R4 0.0, R5 0.0, R6 0.0, R7 0.0, R8 0.0

