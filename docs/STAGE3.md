# Stage 3: essential checks A2 and A6 (Member 2's device)

Code: `scripts/stage3_checks.py`. These checks only affect how the results are READ, not how
the loop runs, so they can run while the pilots or the main experiment are running (in
another Git Bash window).

## A2: is gpt-oss-120b good enough as the oracle? (about 1,100 calls, under $2)

```bash
python scripts/stage3_checks.py a2 --dry-run
python scripts/stage3_checks.py a2
```
- Math: gpt-oss-120b on the 100 frozen AIME probe problems. Pass: at least 90% right.
  (The record names GSM8K or MATH; only AIME is frozen, and it is harder, so this is stricter.)
- Medical: gpt-oss-120b and Qwen on all 500 MedThink-Bench questions. Pass: at least 85% right
  on the questions where the two agree; the number dropped is reported.
- Result: docs/STAGE3_A2.md, ending with the setting for the analysis (`--oracle-passed-a2 yes|no`).

## A6: reference-free versus anchored judge, and the H2 baseline (about 3,000 calls, under $1)

```bash
python scripts/stage3_checks.py a6 --dry-run
python scripts/stage3_checks.py a6
```
- The dry run first finds the field in MedThink-Bench that holds the expert scoring points. If
  it cannot, it stops and lists the record's fields: paste them to Claude, then rerun with
  `--rationale-field <name>`.
- A6: does the reference-free judge give higher scores than the anchored judge (95% interval
  of the difference above zero)? Reported either way.
- H2 baseline: the loop judge on the 200 probe questions; the share of accepted answers that
  are wrong by the answer key. docs/STAGE3_A6.md ends with `--h2-baseline <value>`.

Both are resumable: if one stops on an API error, run the same command again.

## Second oracle for the medical arm (A2 rule, decision 10b)

The A2 rule counts, in medicine, only questions where gpt-oss-120b and Qwen agree. The loop
itself runs only gpt-oss-120b on its generated questions, so after each medical run:
```bash
python scripts/oracle2_pass.py <medical run id> --dry-run
python scripts/oracle2_pass.py <medical run id>
```
Qwen answers every valid generated question (cents, under an hour). The analysis then counts
only agreed questions:
```bash
python scripts/analyze.py --block-size 3 --oracle2-dir analysis/oracle2 ...
```
Without `--oracle2-dir`, the report says the two-oracle rule was not applied.

## A2 rerun with max_tokens 16384 (30 Nov 2026, decision record row 40)

The first A2 run (oracle and second judge at max_tokens 8192) failed: math 69% (rule 90%),
medical 83.3% on 293 agreed questions (rule 85%). 19 of 100 math oracle replies and 149 of
500 Qwen replies were cut off. Its report is kept as `docs/STAGE3_A2_run1_8192.md` and
`analysis/stage3/a2_run1_8192.json`. The rerun uses 16384 for both oracles; the pass marks are
unchanged, and both runs are reported. max_tokens is part of each request's identity, so the
rerun sends all 1100 calls again (estimated $4-7, a few hours).
