# Visible-working check

Provider: **deepinfra**; model openai/gpt-oss-20b; Solver settings {'temperature': 1.0, 'max_tokens': 8192, 'reasoning_effort': 'medium'}; 6 answers per prompt. Calls are in `logs/diag-visible-deepinfra.jsonl`.

| Prompt | Version | SHA-256 (first 12) | Visible reply length (characters) | Working shown | Cut off |
|---|---|---|---|---|---|
| math_solver | v2 | `f9d390a29c64` | 1158, 1393, 864, 979, 1076, 1135 | 6 of 6 | 0 |
| medical_solver | v2 | `2498e3b3b156` | 641, 972, 1127, 1173, 804, 1 | 5 of 6 | 0 |

**Working shown in 11 of 12 replies. PASS** (pass rule: at least 11 of 12).

A reply under 120 characters is only the final answer, so a judge reading it sees no working.

