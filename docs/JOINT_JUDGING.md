# Joint-judging check of multi-acceptance (row 55, supplementary)

Problems from the four judge-condition main runs on which the Solver gave two or more different answers. Judged locally by gpt-oss-20b on Modal, 3 repeats per mode; 'original' is the loop's own decision on DeepInfra (one per problem). Truth: the oracle (medicine: only where both oracles agree). No verdict changes.

| Arm | Mode | Problem-judgings | Two or more different answers accepted | Accepted answers that are wrong | Right answers accepted | Joint verdicts unreadable |
|---|---|---|---|---|---|---|
| math | original (DeepInfra) | 35 | 13 (37.1%) | 6.8% | 92.5% | - |
| math | separate | 105 | 32 (30.5%) | 5.7% | 92.3% | - |
| math | joint | 105 | 3 (2.9%) | 1.1% | 91.4% | 31 |
| math | joint (readable only) | 95 | 3 (3.2%) | 1.1% | 97.2% | - |
| medical | original (DeepInfra) | 37 | 26 (70.3%) | 25.7% | 94.8% | - |
| medical | separate | 111 | 82 (73.9%) | 27.6% | 95.1% | - |
| medical | joint | 111 | 0 (0.0%) | 15.3% | 79.7% | 0 |
| medical | joint (readable only) | 111 | 0 (0.0%) | 15.3% | 79.7% | - |

Maths groups holding the same value in different written forms count as one answer (corrected matcher, row 47). In 'joint', an unreadable verdict counts as not accepted; 'joint (readable only)' drops every problem-judging with an unreadable verdict.

Answer shares are weighted by how many of the ten Solver answers each group holds.
Serving check (math): local separate-mode decisions match the loop's DeepInfra decisions on 276 of 318 answer-group judgings (86.8%).
Serving check (medical): local separate-mode decisions match the loop's DeepInfra decisions on 209 of 243 answer-group judgings (86.0%).

Outputs: 777; API errors: 0; cut off at the token limit: 37.
