# Stage 3, A2: is gpt-oss-120b accurate enough to be the oracle?

Provider: **deepinfra**. Calls are in `logs/stage3-a2-deepinfra.jsonl`. max_tokens: oracle 16384, second judge 16384.

| Check | Result | 95% interval | Rule | Pass? |
|---|---|---|---|---|
| Math: gpt-oss-120b on 100 AIME probe problems | 69.0% | 59.0% to 78.0% | at least 90% | NO |
| Medical: gpt-oss-120b on the 354 questions where it agrees with Qwen | 76.8% | 72.0% to 81.4% | at least 85% | NO |

Math by set: aime_2025 16/26, aime_2026 17/24, aimo_validation_aime 36/50.
Medical: the two oracles agreed on 354 of 500 questions (146 dropped); gpt-oss-120b alone was right on 60.2% of all 500.
No answer (cut off or unreadable): math oracle 1 of 100; medical gpt-oss-120b 0, Qwen 52 of 500.

Note: the record names GSM8K or MATH for the math check; only AIME is frozen, and it is harder than the loop's problems, so the math check is stricter than planned.

**A2 overall: FAIL.** Use this in the analysis: `--oracle-passed-a2 no --oracle-passed-a2-math no --oracle-passed-a2-medical no` (main reading: each arm separately; A2 as a whole is reported too, decision 41).
