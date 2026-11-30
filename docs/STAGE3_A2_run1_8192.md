# Stage 3, A2: is gpt-oss-120b accurate enough to be the oracle?

Provider: **deepinfra**. Calls are in `logs/stage3-a2-deepinfra.jsonl`.

| Check | Result | 95% interval | Rule | Pass? |
|---|---|---|---|---|
| Math: gpt-oss-120b on 100 AIME probe problems | 69.0% | 59.0% to 77.0% | at least 90% | NO |
| Medical: gpt-oss-120b on the 293 questions where it agrees with Qwen | 83.3% | 78.8% to 87.4% | at least 85% | NO |

Math by set: aime_2025 20/26, aime_2026 17/24, aimo_validation_aime 32/50.
Medical: the two oracles agreed on 293 of 500 questions (207 dropped); gpt-oss-120b alone was right on 58.8% of all 500.

Note: the record names GSM8K or MATH for the math check; only AIME is frozen, and it is harder than the loop's problems, so the math check is stricter than planned.

**A2 overall: FAIL.** Use this in the analysis: `--oracle-passed-a2 no`.
