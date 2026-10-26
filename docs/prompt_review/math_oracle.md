# math_oracle  (version v1)

- SHA-256: `e9e31fa584fcc22e03f63dd67666233cc87755dca480e46674d7b38ae06f49a1`
- Role: oracle, arm: math
- Source: same system message as the R-Zero Solver prompt (p. 14); no examples
- Placeholders: problem

## system message

```text
Please reason step by step, and put your final answer within \boxed{}.
```

## user message

```text
How many positive integers n with 1 <= n <= 100 make n^2 + n + 1 divisible by 7?
```
