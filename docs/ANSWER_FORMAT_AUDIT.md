# Answer-format audit (row 47)

A worked answer such as "72+18 = 90" did not match "90" in the maths answer comparison. Fixed: the value after the last "=" is used. Measured from stored replies; no API calls.

## 1. Maths main runs

| Run | Problems | Solver answers in worked form | Oracle answers in worked form | Truth labels that change (wrong to right / right to wrong) |
|---|---|---|---|---|
| main-math-checker-deepinfra | 36 | 19 of 349 | 3 of 36 | 12 of 60 groups (12 / 0) |
| main-math-judge-deepinfra | 36 | 20 of 338 | 4 of 36 | 17 of 77 groups (17 / 0) |
| main-math-checker-s20261023-deepinfra | 36 | 39 of 336 | 3 of 36 | 16 of 88 groups (16 / 0) |
| main-math-judge-s20261023-deepinfra | 34 | 13 of 314 | 1 of 34 | 11 of 64 groups (11 / 0) |

**Checker condition** (what the loop did cannot be changed; this is how far its own grading was off):

| Run | Solver answers wrongly rejected | Problems whose accepted count changes | Problems that would move in or out of the 3-7 keep band |
|---|---|---|---|
| main-math-checker-deepinfra | 15 | 9 | 1 |
| main-math-checker-s20261023-deepinfra | 23 | 10 | 2 |

**Judge condition:**

| Run | Problems with 2+ different accepted answers: as recorded / after the fix | Problems where the judge accepted one form of a value and rejected another form of the same value |
|---|---|---|
| main-math-judge-deepinfra | 14 / 9 | 1 |
| main-math-judge-s20261023-deepinfra | 11 / 4 | 1 |

## 2. A2 maths (gpt-oss-120b on 100 AIME problems; pass mark 90%)

| A2 run | As recorded | Re-scored with the fix (95% Wilson) | Answers in worked form | No answer | Pass after the fix? |
|---|---|---|---|---|---|
| a2_run1_8192.json | 69 of 100 | 69 of 100 = 69.0% (59.4% to 77.2%) | 1 | 19 | no |
| a2.json | 69 of 100 | 69 of 100 = 69.0% (59.4% to 77.2%) | 3 | 1 | no |

Next: the corrected analysis, `python scripts/analyze.py ... --fix-answer-format --out-dir analysis/fixed`, which keeps the original report in analysis/ untouched.
