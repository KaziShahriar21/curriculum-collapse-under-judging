"""
Visible-working check (12 calls, about 1 US cent): with the CURRENT Solver prompts, does
gpt-oss-20b write its working in the visible reply, or only the final answer?

Why: the judges read only the visible reply. On DeepInfra, with Solver prompts v1, 6 of 12
replies were only the final answer ("\\boxed{29}", "Answer: A"). Prompts v2 ask for the
working in the reply itself. The group's pass rule: at least 11 of 12 replies show working.

Uses our normal Solver settings (topic_c/config.py), 6 answers for the math Solver prompt
and 6 for the medical one (the prompt-check examples).

    python scripts/visible_answer_check.py
Writes docs/VISIBLE_ANSWER_CHECK.md; calls are logged in logs/diag-visible-<provider>.jsonl.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from topic_c import providers  # noqa: E402
from topic_c.calllog import LoggedLLM  # noqa: E402
from topic_c.config import MODELS, PROVIDER, ROLE_SETTINGS  # noqa: E402

N = 6
PASS_AT = 11          # of 12


def main(argv=None, client=None, log_dir=ROOT / "logs", out_path: Path = ROOT / "docs" / "VISIBLE_ANSWER_CHECK.md"):
    from check_prompts import MIN_WORKING_CHARS, build_messages
    built = build_messages()
    run_id = providers.run_name("diag-visible")
    llm = LoggedLLM(run_id=run_id, log_dir=log_dir, client=client)
    lines = ["# Visible-working check", "",
             f"Provider: **{PROVIDER}**; model {MODELS['loop']}; Solver settings "
             f"{ROLE_SETTINGS['solver']}; {N} answers per prompt. Calls are in `logs/{run_id}.jsonl`.", "",
             "| Prompt | Version | SHA-256 (first 12) | Visible reply length (characters) | Working shown | Cut off |",
             "|---|---|---|---|---|---|"]
    shown_total = 0
    for name, arm in (("math_solver", "math"), ("medical_solver", "medical")):
        p, msgs, _ = built[name]
        lengths, shown, cut = [], 0, 0
        for i in range(N):
            print(f"  {name} {p.version}, answer {i + 1}/{N} ...", flush=True)
            rec = llm.call(msgs, MODELS["loop"], arm=arm, condition="none", round=0, role="solver",
                           item_id=f"diag-visible:{name}:{p.version}", sample_index=i,
                           prompt_id=p.prompt_id, prompt_version=p.version, stage="diagnostic",
                           **ROLE_SETTINGS["solver"])
            if rec.get("error") and rec["error"] != "empty_response_text":
                raise SystemExit(f"API error, stopping: {rec['error'][:300]}")
            n = len((rec.get("response_text") or "").strip())
            lengths.append(n)
            shown += n >= MIN_WORKING_CHARS
            cut += bool(rec.get("cut_off"))
        shown_total += shown
        lines.append(f"| {name} | {p.version} | `{p.sha256[:12]}` | {', '.join(map(str, lengths))} | "
                     f"{shown} of {N} | {cut} |")
    ok = shown_total >= PASS_AT
    lines += ["", f"**Working shown in {shown_total} of {2 * N} replies. "
              f"{'PASS' if ok else 'FAIL'}** (pass rule: at least {PASS_AT} of {2 * N}).", "",
              f"A reply under {MIN_WORKING_CHARS} characters is only the final answer, so a judge "
              "reading it sees no working.", ""]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"Wrote {out_path.relative_to(ROOT) if out_path.is_relative_to(ROOT) else out_path}. Paste it to Claude.")
    return ok, shown_total


if __name__ == "__main__":
    main()
