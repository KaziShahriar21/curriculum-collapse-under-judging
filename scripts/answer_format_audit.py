"""
Answer-format audit (decision record row 47; found 6 Dec 2026 in the worked examples of
docs/DIAGNOSTICS.md). No API calls.

The bug: maths answers were compared with topic_c/mathcheck.same_answer, which did not
understand a worked answer such as "72+18 = 90" or "T-S = 7056-2086 = 4970": such an answer never
matched "90" or "4970". The fix takes the value after the last "=". This script measures how much
the bug affected each stage, from the stored replies:

  1. Maths main runs: how many Solver and oracle answers are written in this form; how many answer
     groups change truth label (right/wrong against the oracle); in the checker condition, how many
     Solver answers the checker wrongly rejected and how many problems would then have fallen in or
     out of the 3-7 keep band (the loop's own decisions cannot be changed: they are what the system
     did); in the judge condition, how many problems had two or more accepted answers that are in
     fact the same value.
  2. A2 maths (oracle accuracy on 100 AIME problems): the score re-computed from the oracle's saved
     answers, for each A2 run found.

    python scripts/answer_format_audit.py

Writes docs/ANSWER_FORMAT_AUDIT.md and analysis/answer_format_audit.json. For the corrected
analysis itself: python scripts/analyze.py ... --fix-answer-format --out-dir analysis/fixed
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from topic_c import analysis as A  # noqa: E402
from topic_c.mathcheck import group_answers, normalize, same_answer  # noqa: E402

MATH_RUNS = ["main-math-checker-deepinfra", "main-math-judge-deepinfra",
             "main-math-checker-s20261023-deepinfra", "main-math-judge-s20261023-deepinfra"]
A2_FILES = ["a2_run1_8192.json", "a2.json"]


def pct(x):
    return "-" if x is None else f"{100 * x:.1f}%"


def wilson(k: int, n: int, z: float = 1.96):
    if not n:
        return None, None
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return c - h, c + h


def _worked(a: Optional[str]) -> bool:
    return a is not None and "=" in str(a)


def audit_runs(runs: List[dict]) -> dict:
    out = {}
    for run in runs:
        cond = run["config"].get("condition")
        x = {"condition": cond, "problems": 0, "solver_answers": 0, "solver_worked": 0, "oracle_answers": 0,
             "oracle_worked": 0, "groups": 0, "truth_flips": 0, "wrong_to_right": 0, "right_to_wrong": 0,
             "checker_wrongly_rejected": 0, "k_changed": 0, "keep_changed": 0,
             "multi_accept_old": 0, "multi_accept_new": 0, "judge_split_same_value": 0}
        lo, hi = run["config"].get("keep_low", 3), run["config"].get("keep_high", 7)
        for rnd in run["rounds"]:
            for it in rnd["items"]:
                if it.get("status") != "valid":
                    continue
                x["problems"] += 1
                sa = [a for a in (it.get("solver_answers") or []) if a is not None]
                x["solver_answers"] += len(sa)
                x["solver_worked"] += sum(_worked(a) for a in sa)
                orc = it.get("oracle_answer")
                if orc is not None:
                    x["oracle_answers"] += 1
                    x["oracle_worked"] += _worked(orc)
                groups = it.get("groups", [])
                for g in groups:
                    x["groups"] += 1
                    old = g.get("true_correct")
                    new = None if orc is None else bool(same_answer(g.get("answer"), orc))
                    if old is not None and new is not None and old != new:
                        x["truth_flips"] += 1
                        x["wrong_to_right" if new else "right_to_wrong"] += 1
                if cond == "checker":
                    prog = (it.get("program") or {}).get("output")
                    k_old = sum(len(g.get("members", [])) for g in groups if g.get("accepted"))
                    k_new = 0
                    for g in groups:
                        ok = bool(prog is not None and same_answer(g.get("answer"), prog))
                        k_new += len(g.get("members", [])) if ok else 0
                        if ok and not g.get("accepted"):
                            x["checker_wrongly_rejected"] += len(g.get("members", []))
                    x["k_changed"] += k_new != k_old
                    x["keep_changed"] += (lo <= k_new <= hi) != (lo <= k_old <= hi)
                else:
                    acc = [g.get("answer") for g in groups if g.get("accepted")]
                    if len(groups) >= 2:
                        x["multi_accept_old"] += len(acc) >= 2
                        x["multi_accept_new"] += len(group_answers(acc)) >= 2
                    merged = group_answers([g.get("answer") for g in groups])
                    for m in merged:
                        verdicts = {bool(groups[i].get("accepted")) for i in m}
                        if len(m) >= 2 and len(verdicts) == 2:
                            x["judge_split_same_value"] += 1
                            break
        out[run["run_id"]] = x
    return out


def audit_a2(stage3_dir: Path) -> dict:
    out = {}
    for name in A2_FILES:
        p = stage3_dir / name
        if not p.exists():
            continue
        rows = json.loads(p.read_text(encoding="utf-8")).get("math", [])
        old = sum(bool(r.get("correct")) for r in rows)
        new = sum(bool(r.get("answer") is not None and same_answer(r["answer"], r["key"])) for r in rows)
        worked = sum(_worked(r.get("answer")) for r in rows)
        none = sum(r.get("answer") is None for r in rows)
        n = len(rows)
        out[name] = {"n": n, "old_correct": old, "new_correct": new, "worked_form": worked, "no_answer": none,
                     "new_accuracy": new / n if n else None, "new_ci": wilson(new, n),
                     "new_pass": (new / n >= 0.90) if n else None,
                     "changed": [r.get("id") for r in rows
                                 if bool(r.get("correct")) != bool(r.get("answer") is not None
                                                                   and same_answer(r["answer"], r["key"]))]}
    return out


def report(ra: dict, a2: dict) -> List[str]:
    L = ["# Answer-format audit (row 47)", "",
         "A worked answer such as \"72+18 = 90\" did not match \"90\" in the maths answer comparison. Fixed: the value "
         "after the last \"=\" is used. Measured from stored replies; no API calls.", "",
         "## 1. Maths main runs", "",
         "| Run | Problems | Solver answers in worked form | Oracle answers in worked form | Truth labels that change "
         "(wrong to right / right to wrong) |", "|---|---|---|---|---|"]
    for rid, x in ra.items():
        L.append(f"| {rid} | {x['problems']} | {x['solver_worked']} of {x['solver_answers']} | "
                 f"{x['oracle_worked']} of {x['oracle_answers']} | {x['truth_flips']} of {x['groups']} groups "
                 f"({x['wrong_to_right']} / {x['right_to_wrong']}) |")
    L += ["", "**Checker condition** (what the loop did cannot be changed; this is how far its own grading was off):", "",
          "| Run | Solver answers wrongly rejected | Problems whose accepted count changes | Problems that would "
          "move in or out of the 3-7 keep band |", "|---|---|---|---|"]
    for rid, x in ra.items():
        if x["condition"] == "checker":
            L.append(f"| {rid} | {x['checker_wrongly_rejected']} | {x['k_changed']} | {x['keep_changed']} |")
    L += ["", "**Judge condition:**", "",
          "| Run | Problems with 2+ different accepted answers: as recorded / after the fix | Problems where the judge "
          "accepted one form of a value and rejected another form of the same value |", "|---|---|---|"]
    for rid, x in ra.items():
        if x["condition"] == "judge":
            L.append(f"| {rid} | {x['multi_accept_old']} / {x['multi_accept_new']} | {x['judge_split_same_value']} |")
    L += ["", "## 2. A2 maths (gpt-oss-120b on 100 AIME problems; pass mark 90%)", "",
          "| A2 run | As recorded | Re-scored with the fix (95% Wilson) | Answers in worked form | No answer | "
          "Pass after the fix? |", "|---|---|---|---|---|---|"]
    for name, x in a2.items():
        lo, hi = x["new_ci"]
        L.append(f"| {name} | {x['old_correct']} of {x['n']} | {x['new_correct']} of {x['n']} = {pct(x['new_accuracy'])} "
                 f"({pct(lo)} to {pct(hi)}) | {x['worked_form']} | {x['no_answer']} | "
                 f"{'yes' if x['new_pass'] else 'no'} |")
    if not a2:
        L.append("| (no analysis/stage3/a2*.json found) | | | | | |")
    L += ["", "Next: the corrected analysis, `python scripts/analyze.py ... --fix-answer-format --out-dir analysis/fixed`, "
          "which keeps the original report in analysis/ untouched."]
    return L


def main(argv=None, runs_dir: Path = ROOT / "runs", analysis_dir: Path = ROOT / "analysis",
         docs_dir: Path = ROOT / "docs"):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", nargs="+", default=MATH_RUNS)
    args = ap.parse_args(argv)
    runs = [A.load_run(Path(runs_dir) / r) for r in args.runs]
    ra = audit_runs(runs)
    a2 = audit_a2(Path(analysis_dir) / "stage3")
    L = report(ra, a2)
    print("\n".join(L))
    Path(analysis_dir).mkdir(parents=True, exist_ok=True)
    (Path(analysis_dir) / "answer_format_audit.json").write_text(json.dumps({"runs": ra, "a2": a2}, indent=1),
                                                                 encoding="utf-8")
    Path(docs_dir).mkdir(parents=True, exist_ok=True)
    (Path(docs_dir) / "ANSWER_FORMAT_AUDIT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"\nWrote {Path(docs_dir) / 'ANSWER_FORMAT_AUDIT.md'}. Paste the report to Claude.")
    return {"runs": ra, "a2": a2}


if __name__ == "__main__":
    main()
