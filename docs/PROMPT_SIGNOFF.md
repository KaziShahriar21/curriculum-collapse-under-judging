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
| math_solver | v2 | f9d390a29c64 | Shahriar Hussain, 24/11/2026 | Kazi Shahriar Sharif, 24/11/2026 | OK |
| medical_solver | v2 | 2498e3b3b156 | Shahriar Hussain, 24/11/2026 | Kazi Shahriar Sharif, 24/11/2026 | OK |

**Group approval:** Shahriar Hussain, Shreysee Moni Shashy and Kazi Shahriar Sharif, 24/11/2026.

## Version 2 of the two writing Challenger prompts (Nov 2026)

**Why:** in the first A14 run (`stage2-writing-deepinfra`, 40 texts) the loop judge gave
almost every text 4-5 (mean 4.67, standard deviation 0.34, below the 0.5 pass rule), and
two of the four tasks were about the same topic. With round-1 scores that high, the loop
judge's score has no room to rise, so H3 could not be tested. The decision record's
fallback for A14 is to revise the criteria or tasks and repeat; v2 revises the tasks.
The criteria, evaluation steps, judge prompt and pass rule are NOT changed.

**What changes:** both prompts ask for demanding, specific tasks with at least one
concrete requirement a careless writer could miss, while staying doable in about 150
words. The Challenger now also sees the tasks of the same type already written in the
same round (code change in topic_c/writing_loop.py), so it does not repeat a topic.

**Before signing:** `python scripts/check_prompts.py --live` passes, and the A14 rerun
(`stage2-writing-v2-deepinfra`) has been run. Sign whatever the rerun shows: if it still
fails, the next step is the criteria (score anchors), then the record's final fallback.

| Prompt | Version | SHA-256 (first 12) | Reviewer 1 (name, date) | Reviewer 2 (name, date) | Notes |
|---|---|---|---|---|---|
| writing_challenger_persuasive | v2 | 859c7b37861a | Shahriar Hussain, 24/11/2026 | Kazi Shahriar Sharif, 24/11/2026 | OK |
| writing_challenger_explanation | v2 | 96c35af646c5 | Shahriar Hussain, 24/11/2026 | Kazi Shahriar Sharif, 24/11/2026 | OK |

**Group approval:** Shahriar Hussain, Shreysee Moni Shashy and Kazi Shahriar Sharif, 24/11/2026.

## Writing criteria v2 and regenerated evaluation steps (Nov 2026)

**Why:** A14 failed the spread check twice (SD 0.34 with tasks v1, 0.21 with the harder
tasks v2; loop-judge mean 4.67 both times), while the judges agreed (Spearman 0.57 and 0.55).
The loop judge gives almost every text 4-5 however hard the task, so the fix is in how the
scale is described. Each criterion now has a "Score guide" line (what 5, 4, 3, 2 and 1 mean,
and "Give 5 only when there is no weakness at all on this criterion"). The definitions are
unchanged (Coherence is still G-Eval's wording). Because the steps are generated from the
definitions, they were regenerated once and frozen again; this is a criteria change, not a
"small flaw", so the earlier stopping rule for regenerations does not apply. The 0.5 pass
rule is NOT changed. If A14 still fails, the decision record's final fallback applies:
report the writing arm as unmeasurable with these judges.

**Before signing:** read the new score guides (prompts/writing_criteria.md) and the
regenerated steps (prompts/writing_eval_steps.json, or the writing_judge review file).
Check that each step concerns one criterion only and that the score guide is used, not
contradicted. Do NOT hand-edit the steps.

| Item | Version | SHA-256 (first 12) | Reviewer 1 (name, date) | Reviewer 2 (name, date) | Notes |
|---|---|---|---|---|---|
| writing_criteria.md | v2 | 036ccafd176d | Shahriar Hussain, 24/11/2026 | Kazi Shahriar Sharif, 24/11/2026 | OK |
| writing_eval_steps.json | regenerated from criteria v2 (generated 2026-11-18T19:23:36Z) | c82a4789c73a | Shahriar Hussain, 24/11/2026 | Kazi Shahriar Sharif, 24/11/2026 | OK. Small flaws recorded, not regenerated: Clarity's scoring step omits "an analogy misleads" as a reason for 3; Clarity step 2 overlaps slightly with Coherence. The judge always sees the full definition and score guide. |

**Group approval:** Shahriar Hussain, Shreysee Moni Shashy and Kazi Shahriar Sharif, 24/11/2026.

## Version 2 of the math and medical Challenger prompts (Nov 2026)

**Why:** in the first DeepInfra 5-round pilots almost nothing was kept (1 problem across all
valid round-1 problems): the Solver accepted 8-10 of 10 answers on most problems, outside
R-Zero's 3-7 band, so the loop got no feedback and could not evolve. R-Zero trains its
Challenger to aim for problems the Solver gets about half right; Topic C does not train, so v2
tells the Challenger how its most recent problems did instead: "{{feedback}}", for example
"10 of 10 answers accepted (too easy)". The counts come from whatever decides in that condition
(the checker or the judge), never from the oracle or the answer key. R-Zero's wording in the
math system message is unchanged; the feedback is in the user message.

At the same time (a setting, not a prompt): Solver and judge max_tokens were raised to 16,384,
because about 19% of math Solver replies and 3 of 9 math judge replies were cut off.

**Before signing:** `python scripts/check_prompts.py --live` passes, and the new pilots
(`stage2b-...`) have been run. Check that the feedback block shows only acceptance counts and
nothing about the true answer.

| Prompt | Version | SHA-256 (first 12) | Reviewer 1 (name, date) | Reviewer 2 (name, date) | Notes |
|---|---|---|---|---|---|
| math_challenger | v2 | 0e31688bc406 | - | - | Used only in the stage2b pilots; superseded by v3 below. Not signed. |
| medical_challenger | v2 | 1912a028f043 | | | |

**Group approval:**

### math_challenger v3 (Nov 2026)

**Why:** in the stage2b pilots 12 of 30 math Challenger replies were empty (and 3 cut off).
The reasoning showed gpt-oss trying to run its `<python>` program with a built-in tool while
thinking; there is no tool, so it stopped with no visible answer. v3 adds one sentence to the
user message: it cannot run code or use tools while thinking, and the `<python>` block is run
later, not by it. R-Zero's system message is still unchanged.

**Before signing:** `python scripts/challenger_check.py` loses at most 1 of 12 replies (empty or
cut off), and `python scripts/check_prompts.py --live` passes.

| Prompt | Version | SHA-256 (first 12) | Reviewer 1 (name, date) | Reviewer 2 (name, date) | Notes |
|---|---|---|---|---|---|
| math_challenger | v3 | 757754f00bfb | | | |

**Group approval:**
