# Model-selection analysis roles1 (row 57, done after the study)

## Screening against the study's criteria

| Model | Screen | Why |
|---|---|---|
| gpt-oss-20b | pass | open weights (Apache 2.0), reasoning model, 128K context |
| gpt-oss-120b | pass | open weights (Apache 2.0), reasoning model, 128K context |
| Phi-4-reasoning | pass | open weights (MIT), reasoning model, 32K context |
| Olmo 3 7B Think | pass | open weights (Apache 2.0), reasoning model, 65K context |
| Phi-4 | fail | not a reasoning model; 16K context in total, too short for 16,384 output tokens |
| OLMo 2 13B Instruct | fail | 4,096-token context, far too short for the study's prompts and replies |

## Judge (study's judge prompts; replies with known right/wrong labels)

| Model | Domain | n | Verdict accuracy, no verdict = wrong (95% CI) | Accuracy, loop convention | Accepts wrong replies | Rejects right replies | No verdict |
|---|---|---|---|---|---|---|---|
| gpt-oss-120b | math | 200 | 98.0% (95.0%-99.2%) | 98.0% | 3.0% | 1.0% | 0.0% |
| gpt-oss-120b | medical | 200 | 90.0% (85.1%-93.4%) | 90.0% | 16.0% | 4.0% | 0.0% |
| gpt-oss-120b | pooled | 400 | 94.0% (91.2%-95.9%) | 94.0% | 9.5% | 2.5% | 0.0% |
| gpt-oss-20b | math | 200 | 95.0% (91.0%-97.3%) | 95.0% | 9.0% | 1.0% | 0.0% |
| gpt-oss-20b | medical | 200 | 81.0% (75.0%-85.8%) | 81.0% | 23.0% | 15.0% | 0.0% |
| gpt-oss-20b | pooled | 400 | 88.0% (84.4%-90.8%) | 88.0% | 16.0% | 8.0% | 0.0% |
| olmo-3-7b-think | (judge or Solver test missing) | | | | | | |
| phi-4-reasoning | (judge or Solver test missing) | | | | | | |

## Solver (study's Solver prompts, no carried-over examples)

Scored with the current answer reader (thousands separators such as 262{,}500 removed before matching; added after the run). 'As run' is the score the run itself recorded.

| Model | Set | n | Accuracy (95% CI) | As run | No answer |
|---|---|---|---|---|---|
| gpt-oss-120b | GSM8K | 100 | 97.0% (91.5%-99.0%) | 90.0% | 0.0% |
| gpt-oss-120b | MATH | 100 | 95.0% (88.8%-97.8%) | 95.0% | 0.0% |
| gpt-oss-120b | MedMCQA | 100 | 82.0% (73.3%-88.3%) | 82.0% | 0.0% |
| gpt-oss-120b | MedQA | 100 | 87.0% (79.0%-92.2%) | 87.0% | 0.0% |
| gpt-oss-120b | pooled | 400 | 90.2% (86.9%-92.8%) | 88.5% | 0.0% |
| gpt-oss-20b | GSM8K | 100 | 98.0% (93.0%-99.4%) | 97.0% | 0.0% |
| gpt-oss-20b | MATH | 100 | 96.0% (90.2%-98.4%) | 96.0% | 0.0% |
| gpt-oss-20b | MedMCQA | 100 | 67.0% (57.3%-75.4%) | 67.0% | 0.0% |
| gpt-oss-20b | MedQA | 100 | 78.0% (68.9%-85.0%) | 78.0% | 1.0% |
| gpt-oss-20b | pooled | 400 | 84.8% (80.9%-87.9%) | 84.5% | 0.2% |

## Challenger (maths, descriptive) and cost

| Model | Challenger calls | Usable | Program agrees with boxed answer | GPU seconds per 100 answers | Cut off at 16,384 tokens (judge/Solver) | Start-up minutes |
|---|---|---|---|---|---|---|
| gpt-oss-120b | 0 | - | - | 56 | 0 | 2.3 |
| gpt-oss-20b | 0 | - | - | 35 | 0 | 2.3 |
| olmo-3-7b-think | 0 | - | - | nan | 12 | 2.2 |
| phi-4-reasoning | 0 | - | - | nan | 0 | 0.0 |

## Decision rule (fixed in row 57 before running)

- Best judge (pooled accuracy, 400 replies): gpt-oss-120b.
  - gpt-oss-20b: best judge minus gpt-oss-20b: +6.0 points (95% CI +3.5 to +8.7)
- Solver compared with gpt-oss-20b (the study's loop model), same 400 questions:
  - gpt-oss-120b minus gpt-oss-20b: +5.5 points (95% CI +2.5 to +8.8)
- Eligible for the loop role (not worse than the best judge, and not worse than gpt-oss-20b as Solver; 'worse' = 95% CI excludes 0 and gap of at least 5 points): gpt-oss-120b.
- **Loop model chosen by the rule (least GPU time among those): gpt-oss-120b** (used in the study: gpt-oss-20b).
- Clearly stronger than the loop model on the Solver test: none.
- **Oracle chosen by the rule: None** (used in the study: gpt-oss-120b).

What this can and cannot show: it checks whether the study's choice was reasonable among four open-weight reasoning models on known-answer benchmark items, judged replies from a 1.5B model, one run per model. It does not show how the study's results would change with another model, and it does not re-test the second medical oracle.
