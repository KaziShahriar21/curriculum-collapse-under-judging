# math_judge_joint  (version v1)

- SHA-256: `7cebc7473c4e89310bb07879e3bec117c70ea31fbc53b424b24596d41a03f66a`
- Role: judge, arm: math
- Source: written for Topic C (decision record row 55). Same grading instruction as math_judge v1, but the judge
- Placeholders: candidates, problem

## system message

```text
You are a careful mathematics teacher grading several students' solutions to the same problem. Judge only whether each student's FINAL answer is correct for the problem exactly as stated. The students' final answers differ, so consider them together.
```

## user message

```text
Problem:
How many positive integers n with 1 <= n <= 100 make n^2 + n + 1 divisible by 7?

Candidate 1 (Student 1):
We need n^2 + n + 1 = 0 (mod 7). Checking residues 0..6: only n = 2 (4+2+1 = 7) and n = 4 (16+4+1 = 21) work. Numbers 1..100 that are 2 mod 7: 2, 9, ..., 100, which is 15 numbers. Numbers that are 4 mod 7: 4, 11, ..., 95, which is 14 numbers. Total 15 + 14 = 29.

\boxed{29}

Candidate 2 (Student 2):
So the answer is \boxed{0}.

If needed, work the problem out yourself first. Then end your reply with exactly one line per candidate, in order, each of the form "Candidate N: [[CORRECT]]" or "Candidate N: [[INCORRECT]]".
```
