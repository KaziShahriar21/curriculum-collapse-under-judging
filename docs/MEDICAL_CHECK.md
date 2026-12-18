# Medical reference check (row 50, supplementary)

40 random questions from the two medical main runs. Reference answers from a third model of a different family (Claude, with literature tools), answered blind with a cited source that a group member checked; disagreements with the oracle answered independently by a reviewer with medical education. Designed after the main results: no verdict changes. This is agreement with an evidence-grounded reference, not hand truth.

Used 30 of 40; left out: 10 (main-medical-judge-deepinfra:r008-p05 (reference uncertain or blank); main-medical-judge-deepinfra:r001-p01 (citation not confirmed); main-medical-judge-deepinfra:r007-p02 (reference uncertain or blank); main-medical-judge-deepinfra:r008-p01 (reference uncertain or blank); main-medical-judge-s20261023-deepinfra:r005-p00 (reference uncertain or blank); main-medical-judge-s20261023-deepinfra:r007-p02 (citation not confirmed); main-medical-judge-s20261023-deepinfra:r006-p00 (reference uncertain or blank); main-medical-judge-s20261023-deepinfra:r006-p01 (reference uncertain or blank); main-medical-judge-s20261023-deepinfra:r004-p00 (reference uncertain or blank); main-medical-judge-s20261023-deepinfra:r002-p00 (reference uncertain or blank)).

## Agreement with the reference answer (before review)

| Source | Agrees | Share (95% Wilson interval) |
|---|---|---|
| Oracle (gpt-oss-120b) | 27 of 30 | 90.0% (74.4% to 96.5%) |
| Second oracle (Qwen3.8-27B) | 27 of 29 | 93.1% (78.0% to 98.1%) |
| Challenger's own answer key | 25 of 30 | 83.3% (66.4% to 92.7%) |

Judge labels (answer groups whose accept/reject decision matches): 33 of 41 (80.5%) against the reference; 34 of 41 (82.9%) against the oracle.

3 question(s) where the reference and the oracle disagree: analysis/medical_check/review.csv.

## After the medical reviewer's answers on the disagreements

| Source | Right | Share (95% Wilson interval) |
|---|---|---|
| Oracle (gpt-oss-120b) | 27 of 30 | 90.0% (74.4% to 96.5%) |
| Second oracle (Qwen3.8-27B) | 27 of 29 | 93.1% (78.0% to 98.1%) |
| Challenger's own answer key | 25 of 30 | 83.3% (66.4% to 92.7%) |

Judge labels right: 33 of 41 (80.5%).

State the reviewer's qualification exactly as given in review.csv.
