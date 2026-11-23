# Prompts

Each file has a header (`# prompt_id`, `# version`, `# role`, `# arm`, `# source`) and
`=== system ===` / `=== user ===` sections. Placeholders are `{{name}}`.
Load with `topic_c.prompts.load_prompt(name)`; the file's SHA-256 is kept with it.
**Never edit a prompt after Stage 1 starts; make a new version (v2) and record why.**

| File | Role | Source |
|---|---|---|
| math_challenger | Challenger | R-Zero p.15, adapted: adds a hidden `<python>` program (decision 6) and `{{history}}` carry-over |
| math_solver | Solver | v2: R-Zero p.14 system message verbatim plus one sentence asking for the working in the reply; `{{examples}}` (Option B) |
| math_judge | Judge (judge condition) | Our wording; may solve first, like JudgeBench's Arena-Hard judge; ends `[[CORRECT]]`/`[[INCORRECT]]` |
| math_oracle | Oracle (gpt-oss-120b) | R-Zero solver system message, no examples |
| medical_challenger | Challenger | Our wording; exam-style, 4–5 options, `{{domain}}`, `{{history}}` |
| medical_solver | Solver | v2: our wording; numbered steps in the reply itself, `Answer: <letter>`, `{{examples}}` |
| medical_judge | Loop judge | MedThink-Bench reference-free prompt verbatim + one added field `final_answer_correct` |
| medical_judge_anchored | Oracle-side scoring | MedThink-Bench with-scoring-point prompt verbatim; one call per scoring point (temp 0.1, max_tokens 4096) |
| medical_judge_reference_free_medthink | A6 comparison | MedThink-Bench reference-free prompt, fully verbatim |
| medical_oracle | Oracle | medical_solver without examples |
| writing_challenger_persuasive / _explanation | Challenger | v2: our wording (decision 7a); demanding, specific tasks with a concrete requirement (A14 spread) |
| writing_solver | Solver | Our wording; about 150 words |
| writing_judge | Judge | G-Eval structure; one call per criterion |
| writing_steps_generator | Steps generator | G-Eval auto-CoT; run once per criterion, then freeze the output into writing_criteria.md |
| writing_criteria.md | — | Criterion definitions (Coherence from G-Eval; Fluency, Relevance, Argument strength, Clarity for the reader) |

## Still to do before Stage 1
1. Run `writing_steps_generator` once per criterion; paste the steps into `writing_criteria.md`; commit.
2. Group check of every prompt (wording, placeholders) and sign-off.
