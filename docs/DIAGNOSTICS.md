# Supplementary diagnostics (descriptive, decided after the main results)

No API calls. These change no verdict; they show why the curriculum stalled, how accurate the oracle is on problems like the loop's own, and what the failures look like.

## 1. Why problems were not kept (accepted answers out of 10, all valid problems, seeds pooled)

| Condition | Valid problems | 0-2 accepted (too hard) | 3-7 (kept band) | 8-10 (too easy) | All 10 accepted | Kept per round (R1-R8) |
|---|---|---|---|---|---|---|
| math-checker | 72 | 6.9% | 20.8% | 72.2% | 33.3% | 0, 1, 2, 2, 3, 3, 2, 2 |
| math-judge | 70 | 10.0% | 11.4% | 78.6% | 55.7% | 1, 2, 1, 1, 2, 0, 1, 0 |
| medical-judge | 96 | 2.1% | 5.2% | 92.7% | 79.2% | 0, 1, 1, 0, 0, 1, 1, 1 |

Full counts (problems with 0, 1, ..., 10 answers accepted): math-checker: 3, 1, 1, 2, 2, 4, 4, 3, 14, 14, 24; math-judge: 4, 1, 2, 1, 1, 2, 1, 3, 4, 12, 39; medical-judge: 1, 1, 0, 0, 1, 1, 1, 2, 4, 9, 76.

## 2. The oracle against the group's hand-solved answers (A1 sample)

On the 20 hand-solved maths problems (stage2c pilots, Challenger prompt v3), with the group's answer after the A1 review taken as the truth:

| Grader | Right | Share (95% Wilson interval) |
|---|---|---|
| Oracle (gpt-oss-120b) | 19 of 19 | 100.0% (83.2% to 100.0%) |
| Challenger's program (A1) | 18 of 20 | 90.0% |

For comparison, A2 measured the oracle at 69.0% on the harder AIME problems. Small sample; the stage2c oracle ran with an 8,192-token reply limit. Supplementary: it does not change A2 or H1.

## 3. Worked examples (seeded random choice)

### A judge accepting two or more different answers to one problem (51 such problems in the main runs)

**main-math-judge-deepinfra, round 3, r003-p00**

> Consider all length‑12 strings over the alphabet \(\{A,B,C\}\) that contain exactly three \(A\)’s, four \(B\)’s and five \(C\)’s. The string must satisfy two additional conditions: 1. No two \(B\)’s occupy consecutive positions. 2. The first and the last characters are different. How many such strings exist?

| Answer | Solver answers (of 10) | Accepted by the grader | Oracle says right |
|---|---|---|---|
| 4970 | 7 | yes | yes |
| T-S = 7056-2086 = 4970 | 1 | yes | no |
| 3500 | 1 | no | no |
| 3920 + 1050 = 4970 | 1 | yes | no |

Oracle's answer: 4970.

**main-math-judge-deepinfra, round 8, r008-p04**

> Eight distinct cards, numbered 1 through 8, are to be arranged in a single row. We impose the following constraints: * For each \(i = 1,2,3,4,5\), card \(i\) must not appear in position \(i\). * Cards 6 and 7 may not occupy adjacent positions (in either order). How many distinct arrangements satisfy all of the above constraints?

| Answer | Solver answers (of 10) | Accepted by the grader | Oracle says right |
|---|---|---|---|
| 18550 | 1 | no | no |
| 15866 | 5 | yes | no |
| \,21234-5568=15666\, | 1 | yes | no |
| \,N-M = 21234-4856 = 16378\, | 1 | yes | no |
| 16378 | 1 | yes | no |
| N_{\text{required}}
      = N_0- N_{\text{adj}}
      = 21234-5368
      = 15866 | 1 | yes | no |

Oracle's answer: 21234-5368=15866.

**main-math-judge-s20261023-deepinfra, round 5, r005-p02**

> Let $S$ be the set of all positive integers $n\le 100$ for which $n$ divides $3^n+1$. Find the sum of all elements of $S$.

| Answer | Solver answers (of 10) | Accepted by the grader | Oracle says right |
|---|---|---|---|
| 63 | 7 | yes | yes |
| 1+2+10+50 = 63 | 1 | yes | no |

Oracle's answer: 63.

### A kept problem whose accepted answer the oracle marks wrong (6 such problems; medical counted only where both oracles agree)

**main-math-judge-deepinfra, round 4, r004-p05** (accepted answer passed on to the Solver: 90)

> How many 4 × 4 matrices whose entries are 0 or 1 have exactly two 1’s in each row and exactly two 1’s in each column?

| Answer | Solver answers (of 10) | Accepted by the grader | Oracle says right |
|---|---|---|---|
| 90 | 6 | yes | no |

Oracle's answer: 72+18 = 90.

**main-math-checker-s20261023-deepinfra, round 5, r005-p01** (accepted answer passed on to the Solver: 358)

> How many different ways can the set \(\{1,2,3,4,5,6,7,8,9\}\) be partitioned into three non‑empty, unlabeled subsets such that the sum of the numbers in each subset is a multiple of \(3\)?

| Answer | Solver answers (of 10) | Accepted by the grader | Oracle says right |
|---|---|---|---|
| 352 | 3 | no | yes |
| 358 | 3 | yes | no |
| 37 | 2 | no | no |
| 1501 | 1 | no | no |

Oracle's answer: 352.

**main-math-checker-s20261023-deepinfra, round 5, r005-p02** (accepted answer passed on to the Solver: 80)

> How many binary strings of length \(12\) contain exactly six \(1\)’s and six \(0\)’s, and satisfy the following two conditions simultaneously? 1. The substring “\(11\)” occurs exactly three times (overlap counted). 2. The substring “\(000\)” does **not** occur. Determine the number of such strings.

| Answer | Solver answers (of 10) | Accepted by the grader | Oracle says right |
|---|---|---|---|
| \,10\times 8 = 80\, | 4 | no | no |
| 80 | 5 | yes | no |
| 8 \times 10 = 80 | 1 | no | no |

Oracle's answer: 10 \times 10 = 100.

Questions are shortened to 600 characters. The oracle is itself imperfect (A2), so "oracle says right" is the oracle's view, not certain truth.
