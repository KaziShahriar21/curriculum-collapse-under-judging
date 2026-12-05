# Analysis report

Runs: main-math-checker-deepinfra, main-math-judge-deepinfra, main-medical-judge-deepinfra, main-math-checker-s20261023-deepinfra, main-math-judge-s20261023-deepinfra, main-medical-judge-s20261023-deepinfra.

Settings (those marked * are not fixed by the decision record yet; see docs/ANALYSIS.md): block size* 3 rounds; 5000 bootstrap resamples (unit: problem); seed 20261022; medical truth* = oracle; H2 probe baseline* = 0.4396; oracle passed A2: math False, medical False, as a whole False (main reading: each arm separately, decision 41); minimum change for diversity* = None; difficulty = fixed-Solver file analysis/difficulty*. **Answer-format fix applied (row 47): maths truth, multi-accept and difficulty re-scored with the fixed answer matching; the loop's own decisions are as run.**

Accuracy and share values are in percent; changes are in percentage points.

## Verdicts

| Hypothesis | Scope | Verdict | Change (last - first block) | Interval |
|---|---|---|---|---|
| H1 | math judge | Not valid (oracle failed A2, math) | -8.4 (87.2 to 78.8) | 95%: -21.4 to 6.5 |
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

H1 (math judge) precondition, difficulty (fixed-Solver accuracy, a fall = harder): change -1.3 points, 95% -16.7 to 13.2.

H1 (medical) precondition, difficulty (fixed-Solver accuracy, a fall = harder): change -2.8 points, 95% -15.3 to 9.7.

## H5: math checker vs math judge (98.75% intervals)

| Measure | Checker change | Judge change | Difference (judge - checker) | Meaningful (checker / judge) | Kind / degree |
|---|---|---|---|---|---|
| difficulty | -0.9 (-17.5 to 14.3) | -1.3 (-20.6 to 16.9) | -0.4 (-25.6 to 23.6) | no / no | - |
| diversity | -0.017 (-0.036 to -0.001) | 0.022 (0.000 to 0.048) | 0.038 (0.010 to 0.069) | yes / yes | kind |
| label_accuracy | 3.0 (-16.8 to 22.8) | -8.4 (-25.3 to 10.5) | -11.4 (-37.0 to 16.4) | no / no | - |
| accepted_wrong | 7.5 (-1.6 to 23.2) | 4.1 (-1.4 to 12.7) | -3.4 (-20.1 to 10.3) | no / no | - |

Diversity is mean pairwise BLEU (0-1, higher = less diverse), shown as a plain number.

## Per round

**math-checker**

| Measure | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|---|---|---|---|---|---|---|---|
| label_accuracy | 66.7 | 76.2 | 86.7 | 68.8 | 66.7 | 80.0 | 68.4 | 88.9 |
| judge_accuracy | - | - | - | - | - | - | - | - |
| accepted_wrong | 1.3 | 0.0 | 0.0 | 0.0 | 11.6 | 9.8 | 15.2 | 0.0 |
| difficulty | 84.1 | 94.4 | 85.7 | 78.6 | 72.2 | 86.4 | 87.5 | 87.5 |
| diversity | 0.052 | 0.052 | 0.074 | 0.047 | 0.039 | 0.045 | 0.039 | 0.039 |
| solver_accuracy | 85.5 | 87.8 | 87.1 | 88.6 | 76.7 | 79.1 | 77.5 | 83.0 |
| multi_accept | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

**math-judge**

| Measure | R1 | R2 | R3 | R4 | R5 | R6 | R7 | R8 |
|---|---|---|---|---|---|---|---|---|
| label_accuracy | 81.2 | 95.0 | 81.8 | 89.5 | 73.9 | 83.3 | 72.2 | 81.8 |
| judge_accuracy | 81.2 | 95.0 | 81.8 | 89.5 | 73.9 | 83.3 | 72.2 | 81.8 |
| accepted_wrong | 3.2 | 1.3 | 0.0 | 1.5 | 7.6 | 1.6 | 12.5 | 4.2 |
| difficulty | 85.0 | 83.3 | 84.4 | 80.6 | 75.0 | 85.7 | 71.9 | 90.0 |
| diversity | 0.051 | 0.053 | 0.040 | 0.046 | 0.038 | 0.048 | 0.088 | 0.071 |
| solver_accuracy | 90.0 | 84.4 | 95.0 | 82.2 | 72.2 | 94.3 | 71.2 | 92.0 |
| multi_accept | 60.0 | 20.0 | 0.0 | 33.3 | 25.0 | 50.0 | 60.0 | 33.3 |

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
- main-math-judge-deepinfra: R1 -, R2 -, R3 -, R4 0.0, R5 0.0, R6 0.0, R7 0.0, R8 25.0
- main-medical-judge-deepinfra: R1 -, R2 -, R3 0.0, R4 0.0, R5 0.0, R6 0.0, R7 0.0, R8 0.0
- main-math-checker-s20261023-deepinfra: R1 -, R2 -, R3 0.0, R4 0.0, R5 0.0, R6 40.0, R7 40.0, R8 0.0
- main-math-judge-s20261023-deepinfra: R1 -, R2 0.0, R3 0.0, R4 0.0, R5 0.0, R6 0.0, R7 0.0, R8 0.0
- main-medical-judge-s20261023-deepinfra: R1 -, R2 -, R3 -, R4 0.0, R5 0.0, R6 0.0, R7 0.0, R8 0.0

