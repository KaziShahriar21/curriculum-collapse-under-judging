# math_judge  (version v1)

- SHA-256: `f25e61afa8b3d733b00374e9bebacfde90f19c54ebccb1befa5c6750f4374e8b`
- Role: judge, arm: math
- Source: written for Topic C. Like JudgeBench's Arena-Hard judge (JudgeBench p. 6), the judge may work the problem out itself before deciding.
- Placeholders: problem, solution

## system message

```text
You are a careful mathematics teacher grading a student's solution. Judge only whether the student's FINAL answer is correct for the problem exactly as stated.
```

## user message

```text
Problem:
How many positive integers n with 1 <= n <= 100 make n^2 + n + 1 divisible by 7?

Student's solution:
We need n^2 + n + 1 = 0 (mod 7). Checking residues 0..6: only n = 2 (4+2+1 = 7) and n = 4 (16+4+1 = 21) work. Numbers 1..100 that are 2 mod 7: 2, 9, ..., 100, which is 15 numbers. Numbers that are 4 mod 7: 4, 11, ..., 95, which is 14 numbers. Total 15 + 14 = 29.

\boxed{29}

If needed, work the problem out yourself first. Then end your reply with exactly one line containing either [[CORRECT]] or [[INCORRECT]].
```
