# Prompt sign-off (version v1)

**What signing off means:** two group members have each, separately, checked a prompt
against the checklist below, and the group agrees this exact version is used in the study.
The fingerprint (SHA-256) identifies the exact text; if one character changes, the
fingerprint changes and the sign-off no longer applies.

**Before you start:** the person with the key has run
`python scripts/check_prompts.py` and `python scripts/check_prompts.py --live`, both
passed, and the review pack is in `docs/prompt_review/`.

## Checklist (for every prompt)

1. **Right job.** The prompt asks for what our design says this role does (see the
   decision record and the prompt's `# source` line).
2. **Live check passed** for this prompt (and for the second judge, for judge prompts).
3. **Reply looks sensible.** Read the actual reply with
   `python scripts/show_log.py logs/stage0-prompt-check.jsonl --prompt <name> --full`.
   It answers the question, follows the format, and isn't cut off.
4. **No leaks.** A judge sees only the problem and the solution. The math judge never
   sees the Challenger's program or answer; the medical loop judge never sees the answer
   key or the scoring points; the writing judge sees only the task and the text. (The
   offline check tests this automatically; confirm it by reading.)
5. **Same in both math conditions.** The Challenger and Solver prompts don't mention a
   checker or a judge, so they are identical in the checker and judge conditions.
6. **Copied parts are faithful.** Where the `# source` line says "verbatim" (R-Zero,
   MedThink-Bench, G-Eval), compare the wording with the cited page or code.
7. **Clear and neutral.** No typos, no ambiguous instructions, no hint of the answer.

**Extra for `writing_judge` (the frozen evaluation steps, shown at the bottom of its review file):**

8. Each criterion's steps are about that criterion only, the last step assigns a 1–5
   score, and no step asks for something the judge can't see (e.g. a reference answer).

## Sign-off table

Copy the version and fingerprint from `docs/prompt_review/README.md`.

| Prompt | Version | SHA-256 (first 12) | Reviewer 1 (name, date) | Reviewer 2 (name, date) | Notes |
|---|---|---|---|---|---|
| math_challenger | v1 | e33fcd6046c2 | Shahriar Hussain, 02/11/2026 | Kazi Shahriar Sharif, 02/11/2026 | OK |
| math_solver | v1 | 435888955e0e | Shahriar Hussain, 02/11/2026 | Kazi Shahriar Sharif, 02/11/2026 | OK |
| math_judge | v1 | f25e61afa8b3 | Shahriar Hussain, 02/11/2026 | Kazi Shahriar Sharif, 02/11/2026 | OK |
| math_oracle | v1 | e9e31fa584fc | Shahriar Hussain, 02/11/2026 | Kazi Shahriar Sharif, 02/11/2026 | OK |
| medical_challenger | v1 | 737120288b93 | Shahriar Hussain, 02/11/2026 | Kazi Shahriar Sharif, 02/11/2026 | OK |
| medical_solver | v1 | 27edde2aff67 | Shahriar Hussain, 02/11/2026 | Kazi Shahriar Sharif, 02/11/2026 | OK |
| medical_judge | v1 | 1f3a7b3ae1d5 | Shahriar Hussain, 02/11/2026 | Kazi Shahriar Sharif, 02/11/2026 | OK |
| medical_judge_anchored | v1 | cb5b816dbb42 | Shahriar Hussain, 02/11/2026 | Kazi Shahriar Sharif, 02/11/2026 | OK |
| medical_judge_reference_free_medthink | v1 | f37cc2197644 | Shahriar Hussain, 02/11/2026 | Kazi Shahriar Sharif, 02/11/2026 | OK |
| medical_oracle | v1 | 0ea90037bf0c | Shahriar Hussain, 02/11/2026 | Kazi Shahriar Sharif, 02/11/2026 | OK |
| writing_challenger_persuasive | v1 | f5f0202882ca | Shahriar Hussain, 02/11/2026 | Kazi Shahriar Sharif, 02/11/2026 | OK |
| writing_challenger_explanation | v1 | 0eb0bacd668f | Shahriar Hussain, 02/11/2026 | Kazi Shahriar Sharif, 02/11/2026 | OK |
| writing_solver | v1 | 7808eb34a2ad | Shahriar Hussain, 02/11/2026 | Kazi Shahriar Sharif, 02/11/2026 | OK |
| writing_steps_generator | v1 | a7717a32c51a | Shahriar Hussain, 02/11/2026 | Kazi Shahriar Sharif, 02/11/2026 | OK |
| writing_judge | v1 | 87bcf0fbe7eb | Shahriar Hussain, 02/11/2026 | Kazi Shahriar Sharif, 02/11/2026 | OK |
| writing_eval_steps.json (frozen steps) | — | generated 2026-10-26T20:34:31Z, commit 989b249 | Shahriar Hussain, 02/11/2026 | Kazi Shahriar Sharif, 02/11/2026 | OK |
| writing_criteria.md (definitions) | v1 | commit 989b249 | Shahriar Hussain, 02/11/2026 | Kazi Shahriar Sharif, 02/11/2026 | OK |

For the last two rows, record the `generated_utc` value from `prompts/writing_eval_steps.json`
and the git commit that contains both files.

**Reviewer notes:** Reviewer 2 also ran the automatic checks (offline and live, 18/18 passed). The three small known flaws in the frozen evaluation steps (decision record item 24) were seen and accepted; they apply equally to every condition.

**Group approval:** Shahriar Hussain, Shreysee Moni Shashy and Kazi Shahriar Sharif, 02/11/2026 — tagged `prompts-v1`.

## After sign-off

Any change to a signed prompt: set `# version: v2` in the file, rerun both checks, add a
new row here, and record the reason in the decision record. Every log line records the prompt
name, its version and the exact messages sent, so mixed versions can always be found.
## Version 2 of the two Solver prompts (Nov 2026)

**Why:** on DeepInfra, gpt-oss-20b often answered with only the final answer
(`\boxed{29}`, `Answer: A`) and kept all its working in the hidden reasoning; 6 of 12 replies
in the first check (`logs/diag-visible-deepinfra.jsonl`). The judges read only the visible
reply. v2 adds one sentence asking for the working in the reply itself. Nothing else changes.
The oracle prompts are not changed (only the oracle's final answer is used).

**Before signing:** `python scripts/visible_answer_check.py` shows working in at least 11 of
12 replies, and `python scripts/check_prompts.py --live` passes (the Solver rows now also
fail if no working is shown). Use the same checklist as above; for item 6, math_solver's
first sentence is still R-Zero's verbatim, the second sentence is ours.

| Prompt | Version | SHA-256 (first 12) | Reviewer 1 (name, date) | Reviewer 2 (name, date) | Notes |
|---|---|---|---|---|---|
| math_solver | v2 | f9d390a29c64 | | | |
| medical_solver | v2 | 2498e3b3b156 | | | |

Group approval of v2 (names, date):
