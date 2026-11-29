"""
Math Challenger check (12 calls, a few US cents): does the math Challenger return a usable
problem, or an empty reply?

Why: in the stage2b pilots 12 of 30 math Challenger replies were empty. gpt-oss tried to run its
<python> program with a built-in tool while reasoning; there is no tool, so it stopped with no
visible answer. math_challenger v3 tells it that it cannot run code. Proposed pass rule: at most
1 of 12 replies empty or cut off.

Half the calls look like round 1 (no history, no feedback); half like a later round (an example
history and feedback), with the loop's Challenger settings. Programs are run in the same sandbox
as in the loop.

    python scripts/challenger_check.py
Writes docs/CHALLENGER_CHECK.md; calls are logged in logs/diag-challenger-<provider>.jsonl.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from topic_c import parsing, providers  # noqa: E402
from topic_c.calllog import LoggedLLM, is_api_failure  # noqa: E402
from topic_c.config import MODELS, PROVIDER, ROLE_SETTINGS  # noqa: E402
from topic_c.mathcheck import same_answer  # noqa: E402
from topic_c.prompts import format_examples, load_prompt  # noqa: E402
from topic_c.sandbox import run_program  # noqa: E402

N = 12
PASS_MAX_LOST = 1
LATER_HISTORY = format_examples([{"q": "Find the remainder when 3^100 is divided by 13."}], keys=("q",),
                                labels=("Problem",))
LATER_FEEDBACK = format_examples([{"q": "Find the remainder when 3^100 is divided by 13.",
                                   "r": "10 of 10 answers accepted (too easy)"}], keys=("q", "r"),
                                 labels=("Problem", "Result"))


def main(argv=None, client=None, log_dir=ROOT / "logs", out_path: Path = ROOT / "docs" / "CHALLENGER_CHECK.md"):
    p = load_prompt("math_challenger")
    run_id = providers.run_name("diag-challenger")
    llm = LoggedLLM(run_id=run_id, log_dir=log_dir, client=client)
    rows, counts = [], {"valid": 0, "empty": 0, "cut_off": 0, "unparsed": 0, "program_ran": 0, "program_matches": 0}
    for i in range(N):
        later = i >= N // 2
        msgs = p.render(history=LATER_HISTORY if later else "(none yet)",
                        feedback=LATER_FEEDBACK if later else "(none yet)")
        print(f"  call {i + 1}/{N} ({'later round' if later else 'round 1'}) ...", flush=True)
        rec = llm.call(msgs, MODELS["loop"], arm="math", condition="none", round=0, role="challenger",
                       item_id=f"diag-challenger:{p.version}", sample_index=i, prompt_id=p.prompt_id,
                       prompt_version=p.version, stage="diagnostic", **ROLE_SETTINGS["challenger"])
        if is_api_failure(rec):
            raise SystemExit(f"API error, stopping: {rec['error'][:300]}")
        text = rec.get("response_text") or ""
        if not text.strip():
            status = "cut_off" if rec.get("cut_off") else "empty"
            prog_ok = match = False
        else:
            q, boxed = parsing.extract_tag(text, "question"), parsing.extract_boxed(text)
            status = "valid" if (q and boxed) else "unparsed"
            prog = run_program(parsing.extract_tag(text, "python"))
            prog_ok, match = prog.ok, bool(prog.ok and same_answer(prog.output, boxed))
        counts[status] += 1
        counts["program_ran"] += prog_ok
        counts["program_matches"] += match
        rows.append((i + 1, "later round" if later else "round 1", status, prog_ok, match,
                     (rec.get("usage") or {}).get("completion_tokens")))
    lost = counts["empty"] + counts["cut_off"]
    ok = lost <= PASS_MAX_LOST
    lines = ["# Math Challenger check", "",
             f"Provider: **{PROVIDER}**; model {MODELS['loop']}; prompt {p.prompt_id} {p.version} "
             f"(`{p.sha256[:12]}`); settings {ROLE_SETTINGS['challenger']}. Calls are in `logs/{run_id}.jsonl`.", "",
             "| Call | Like | Result | Program ran | Program = stated answer | Output tokens |",
             "|---|---|---|---|---|---|"]
    lines += [f"| {n} | {like} | {st} | {'yes' if pr else 'no'} | {'yes' if m else 'no'} | {tok} |"
              for n, like, st, pr, m, tok in rows]
    lines += ["", f"Valid {counts['valid']}, empty {counts['empty']}, cut off {counts['cut_off']}, "
              f"unparsed {counts['unparsed']}; program ran {counts['program_ran']}, program matches the stated "
              f"answer {counts['program_matches']} (of {N}).", "",
              f"**Lost (empty or cut off): {lost} of {N}. {'PASS' if ok else 'FAIL'}** "
              f"(proposed pass rule: at most {PASS_MAX_LOST} of {N}; the stage2b pilots lost 15 of 30).", ""]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"Wrote {out_path.relative_to(ROOT) if out_path.is_relative_to(ROOT) else out_path}. Paste it to Claude.")
    return ok, counts


if __name__ == "__main__":
    main()
