# Oracle comparison in medicine, from existing A2 data (row 51; post-hoc, no new calls)

Both models answered the same 500 MedThink-Bench questions with expert keys in A2 (final run, max_tokens 16384). No answer counts as wrong.

| Model | Right | Accuracy (95% Wilson) | No answer | Accuracy when answered | Output tokens per question | Listed cost per question, US$ | Cost per correct answer, US$ | Median seconds per call |
|---|---|---|---|---|---|---|---|---|
| openai/gpt-oss-120b | 301 of 500 | 60.2% (55.8% to 64.4%) | 0 | 60.2% | 592 | 0.00011 | 0.00019 | 26.7 |
| Qwen/Qwen3.8-27B | 327 of 500 | 65.4% (61.1% to 69.4%) | 52 | 73.0% | 4227 | 0.00797 | 0.01093 | 47.7 |

Paired comparison: gpt-oss-120b right and Qwen wrong on 29 questions, the reverse on 55; exact McNemar p = 0.00604. Difference in accuracy: -5.2 points.
Where both gave the same letter (354 questions), that letter was right on 272 (76.8%).

Costs use the listed DeepInfra prices recorded in topic_c/providers.py (Qwen at its promotional price). Log lines counted: openai/gpt-oss-120b 500, Qwen/Qwen3.8-27B 448.
