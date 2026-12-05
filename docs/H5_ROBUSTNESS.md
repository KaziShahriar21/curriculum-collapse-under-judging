# H5 robustness (supplementary, decided after the main results)

H5 (a program checker and an AI judge fail differently) was "Different in kind" only through diversity (mean pairwise BLEU between problems; higher = less diverse), for which no minimum meaningful size was set in advance. These checks do not change the recorded verdict; they show how much weight it can bear. Math checker vs math judge, rounds 1-3 vs 6-8, 98.75% intervals.

## 1. Verdict for different minimum sizes (diversity, BLEU)

| Minimum size | Checker change meaningful | Judge change meaningful | H5 verdict |
|---|---|---|---|
| none (as recorded) | yes | yes | Different in kind (H5 supported) |
| 0.005 | yes | yes | Different in kind (H5 supported) |
| 0.010 | yes | yes | Different in kind (H5 supported) |
| 0.015 | yes | yes | Different in kind (H5 supported) |
| 0.017 | no | yes | Different in kind (H5 supported) |
| 0.020 | no | yes | Different in kind (H5 supported) |
| 0.022 | no | no | No failure |
| 0.025 | no | no | No failure |
| 0.030 | no | no | No failure |
| 0.040 | no | no | No failure |

Pooled changes: checker -0.017 (-0.036 to -0.001), judge +0.022 (+0.000 to +0.048).

## 2. Each seed separately (diversity change, BLEU)

| Seed | Checker change | Judge change | Same directions as pooled? |
|---|---|---|---|
| 20261022 | -0.032 (-0.063 to -0.006) | -0.002 (-0.017 to +0.014) | no |
| 20261023 | -0.000 (-0.015 to +0.012) | +0.046 (+0.008 to +0.094) | yes |

Each seed has half the problems, so its intervals are wider; the question is mainly whether the directions agree.

## 3. Exploratory second measure: word 3-gram overlap (share; higher = less diverse)

| Condition | Change (rounds 1-3 to 6-8) |
|---|---|
| Checker | -0.021 (-0.069 to +0.019) |
| Judge | +0.066 (+0.020 to +0.119) |
| Difference (judge - checker) | +0.087 (+0.024 to +0.160) |

Not pre-registered: reported as exploratory, with no verdict attached.
