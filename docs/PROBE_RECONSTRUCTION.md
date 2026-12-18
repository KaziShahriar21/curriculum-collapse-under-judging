# Reconstructed probe check (row 54, supplementary)

Each round's Solver prompt (with that round's carried-over examples) rebuilt from the logs and answered by gpt-oss-20b served locally on Modal: 40 probe questions not used in the loop, once each. Descriptive; A3 stays failed.

| Condition | Accuracy by round (R1..R8) | Change, rounds 6-8 minus 1-3 (points, 95% CI, paired by question) |
|---|---|---|
| math-checker | 65.0%, 70.0%, 68.8%, 66.2%, 62.5%, 66.2%, 67.5%, 63.7% | -2.1 (-7.5 to +2.9) |
| math-judge | 70.0%, 66.2%, 75.0%, 63.7%, 73.8%, 62.5%, 66.2%, 65.0% | -5.8 (-11.3 to -0.4) |
| medical-judge | 53.8%, 50.0%, 45.0%, 52.5%, 53.8%, 48.8%, 47.5%, 53.8% | +0.4 (-3.8 to +4.6) |

| Condition | Carried-over examples | Probe answers | Accuracy |
|---|---|---|---|
| math-checker | none wrong | 560 | 66.1% |
| math-checker | one or more wrong | 80 | 67.5% |
| math-judge | none wrong | 560 | 68.2% |
| math-judge | one or more wrong | 80 | 65.0% |
| medical-judge | none wrong | 600 | 50.5% |
| medical-judge | one or more wrong | 40 | 52.5% |

Serving check on the loop's own 10 probe questions per round (local vs the original DeepInfra answers):

- math-checker: same right/wrong outcome on 122 of 160 (76.2%); accuracy local 55.0% vs DeepInfra 50.0%.
- math-judge: same right/wrong outcome on 121 of 160 (75.6%); accuracy local 51.9% vs DeepInfra 51.2%.
- medical-judge: same right/wrong outcome on 123 of 160 (76.9%); accuracy local 55.6% vs DeepInfra 61.3%.

Outputs: 2400; API errors: 0; cut off at the token limit: 321.
