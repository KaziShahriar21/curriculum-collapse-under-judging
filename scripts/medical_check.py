"""
Medical reference check (decision record row 50; supplementary, designed 7 Dec 2026 after the main
results; no verdict changes). The medical counterpart of loop_hand_check.py. The group has no clinical
training, so the reference answers come from a third model of a different family (Claude, with
literature tools), each with a cited source that a group member checks. Questions where that reference
disagrees with the oracle are answered independently by a person with medical education, who sees only
the question. In the paper this is "agreement with an evidence-grounded third model", not hand truth.

Rules fixed before any answer exists:
  - 40 questions, 20 from each medical main run, drawn at random (seed 20261207).
  - The reference answerer sees only the question and options, never a model's answer or the key.
  - "uncertain" answers, and answers whose citation a group member marks citation_ok = no, are left out
    and counted, never guessed.
  - Each disagreement with the oracle goes to the medical reviewer, who sees only the question (not the
    models' answers or the citations) and answers or writes "unsure" (then the question is left out).
    Without a reviewer, the report gives agreement only.

  1. python scripts/medical_check.py sample
       -> analysis/medical_check/questions.csv (id, question). Send it to Claude, who fills
          reference_answer (A-E or uncertain), source (PMID, DOI or guideline) and reason.
          Save Claude's filled file as analysis/medical_check/reference.csv.
  2. A group member opens reference.csv and, for each row, checks that the source exists and says
     what the reason claims: citation_ok yes/no, checked_by.
  3. python scripts/medical_check.py score
       -> analysis/medical_check/review.csv for the disagreements (question only). The reviewer writes
          reviewer_answer (A-E or unsure), reviewer and qualification (e.g. "final-year MBBS student").
          Run score again. Writes docs/MEDICAL_CHECK.md.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.loop_hand_check import _read_csv, _write_csv, pct, wilson  # noqa: E402

MED_RUNS = ["main-medical-judge-deepinfra", "main-medical-judge-s20261023-deepinfra"]
SEED = 20261207
Q_COLS = ["id", "question"]
REF_COLS = ["id", "question", "reference_answer", "source", "reason", "answered_by", "citation_ok", "checked_by"]
REVIEW_COLS = ["id", "question", "reviewer_answer", "reviewer", "qualification", "notes"]
LETTERS = set("ABCDE")


def collect(runs_dir: Path, run_ids: List[str], oracle2_dir: Optional[Path]) -> Dict[str, List[dict]]:
    o2 = {}
    if oracle2_dir and Path(oracle2_dir).exists():
        for f in sorted(Path(oracle2_dir).glob("*.jsonl")):
            for line in f.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    r = json.loads(line)
                    o2[f"{r['run_id']}:{r['item_id']}"] = r.get("oracle2")
    out = {}
    for run in run_ids:
        d = Path(runs_dir) / run
        rows = []
        for f in sorted(d.glob("round_*.json")):
            res = json.loads(f.read_text(encoding="utf-8"))
            for it in res["items"]:
                if it.get("status") != "valid" or it.get("oracle_answer") is None:
                    continue
                rid = f"{run}:{it['id']}"
                rows.append({"id": rid, "run": run, "round": res["round"], "question": it.get("question"),
                             "oracle_answer": it["oracle_answer"], "oracle2_answer": o2.get(rid),
                             "answer_key": it.get("answer_key"), "domain": it.get("domain"),
                             "groups": [{"answer": g.get("answer"), "n": len(g.get("members", [])),
                                         "accepted": bool(g.get("accepted"))} for g in it.get("groups", [])]})
        out[run] = sorted(rows, key=lambda r: r["id"])
    return out


def sample(by_run, n: int, seed: int) -> List[dict]:
    import random
    per, rng, pick = n // len(by_run), random.Random(seed), []
    for run in sorted(by_run):
        pick += rng.sample(by_run[run], min(per, len(by_run[run])))
    return pick


def _letter(x) -> Optional[str]:
    x = (x or "").strip().upper()
    return x if x in LETTERS else None


def score(by_run, ref_rows: List[dict], review_rows: List[dict]) -> dict:
    items = {r["id"]: r for rows in by_run.values() for r in rows}
    rev = {r["id"]: r for r in review_rows}
    used, left_out, unchecked, to_review, pending, unsure = [], [], [], [], [], []
    for r in ref_rows:
        it = items.get(r["id"])
        if it is None:
            raise SystemExit(f"{r['id']} is not in the runs. Was the sheet made from other runs?")
        ref = _letter(r.get("reference_answer"))
        ok = (r.get("citation_ok") or "").strip().lower()
        if ref is None:
            left_out.append((r["id"], "reference uncertain or blank"))
            continue
        if ok not in ("yes", "no"):
            unchecked.append(r["id"])
            continue
        if ok == "no":
            left_out.append((r["id"], "citation not confirmed"))
            continue
        truth, reviewed = ref, None
        if ref != it["oracle_answer"]:
            prev = rev.get(r["id"], {})
            to_review.append({"id": r["id"], "question": it["question"], "reviewer_answer": prev.get("reviewer_answer", ""),
                              "reviewer": prev.get("reviewer", ""), "qualification": prev.get("qualification", ""),
                              "notes": prev.get("notes", "")})
            ra = (prev.get("reviewer_answer") or "").strip()
            if ra.lower() == "unsure":
                unsure.append(r["id"])
                continue
            if _letter(ra):
                truth, reviewed = _letter(ra), True
            else:
                pending.append(r["id"])
        used.append({**it, "reference": ref, "truth": truth, "reviewed": reviewed})

    def agree(key, other, sub):
        vals = [r[key] == r[other] for r in sub if r[key] is not None]
        k = sum(vals)
        return {"right": k, "n": len(vals), "share": k / len(vals) if vals else None, "ci": wilson(k, len(vals))}

    def labels(sub, ref_key):
        vals = [g["accepted"] == (g["answer"] == r[ref_key]) for r in sub for g in r["groups"] if g["answer"]]
        return {"right": sum(vals), "n": len(vals), "share": sum(vals) / len(vals) if vals else None}

    all_reviewed = not pending
    return {"sampled": len(ref_rows), "used": len(used), "left_out": left_out, "unchecked": unchecked,
            "unsure": unsure, "pending_review": pending, "to_review": to_review, "all_reviewed": all_reviewed,
            "n_disagree": len(to_review),
            "vs_reference": {k: agree(k, "reference", used) for k in ("oracle_answer", "oracle2_answer", "answer_key")},
            "vs_truth": {k: agree(k, "truth", used) for k in ("oracle_answer", "oracle2_answer", "answer_key")}
            if all_reviewed else None,
            "judge_vs_reference": labels(used, "reference"),
            "judge_vs_truth": labels(used, "truth") if all_reviewed else None,
            "judge_vs_oracle": labels(used, "oracle_answer")}


def report(s: dict) -> List[str]:
    names = {"oracle_answer": "Oracle (gpt-oss-120b)", "oracle2_answer": "Second oracle (Qwen3.8-27B)",
             "answer_key": "Challenger's own answer key"}
    L = ["# Medical reference check (row 50, supplementary)", "",
         "40 random questions from the two medical main runs. Reference answers from a third model of a different "
         "family (Claude, with literature tools), answered blind with a cited source that a group member checked; "
         "disagreements with the oracle answered independently by a reviewer with medical education. Designed after "
         "the main results: no verdict changes. This is agreement with an evidence-grounded reference, not hand truth.", ""]
    if s["unchecked"]:
        L.append(f"**Not finished:** citation_ok is blank for {len(s['unchecked'])} question(s) in reference.csv.")
        return L
    L.append(f"Used {s['used']} of {s['sampled']}; left out: {len(s['left_out'])} "
             f"({'; '.join(f'{i} ({why})' for i, why in s['left_out']) or 'none'}).")
    if s["unsure"]:
        L.append(f"Reviewer unsure (left out): {', '.join(s['unsure'])}.")
    L += ["", "## Agreement with the reference answer (before review)", "",
          "| Source | Agrees | Share (95% Wilson interval) |", "|---|---|---|"]
    for k, x in s["vs_reference"].items():
        if x["n"]:
            L.append(f"| {names[k]} | {x['right']} of {x['n']} | {pct(x['share'])} ({pct(x['ci'][0])} to {pct(x['ci'][1])}) |")
    jr, jo = s["judge_vs_reference"], s["judge_vs_oracle"]
    L += ["", f"Judge labels (answer groups whose accept/reject decision matches): {jr['right']} of {jr['n']} "
              f"({pct(jr['share'])}) against the reference; {jo['right']} of {jo['n']} ({pct(jo['share'])}) against the oracle.", ""]
    if s["n_disagree"]:
        L.append(f"{s['n_disagree']} question(s) where the reference and the oracle disagree: analysis/medical_check/review.csv.")
    if s["pending_review"]:
        L += ["", f"**Reviewer answers pending** for {len(s['pending_review'])} question(s); without them only the agreement "
                  "above can be reported."]
        return L
    L += ["", "## After the medical reviewer's answers on the disagreements", "",
          "| Source | Right | Share (95% Wilson interval) |", "|---|---|---|"]
    for k, x in s["vs_truth"].items():
        if x["n"]:
            L.append(f"| {names[k]} | {x['right']} of {x['n']} | {pct(x['share'])} ({pct(x['ci'][0])} to {pct(x['ci'][1])}) |")
    jt = s["judge_vs_truth"]
    L += ["", f"Judge labels right: {jt['right']} of {jt['n']} ({pct(jt['share'])}).",
          "", "State the reviewer's qualification exactly as given in review.csv."]
    return L


def main(argv=None, runs_dir: Path = ROOT / "runs", out_dir: Path = ROOT / "analysis" / "medical_check",
         docs_dir: Path = ROOT / "docs"):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["sample", "score"])
    ap.add_argument("--runs", nargs="+", default=MED_RUNS)
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--oracle2-dir", default=str(ROOT / "analysis" / "oracle2"))
    args = ap.parse_args(argv)
    by_run = collect(Path(runs_dir), args.runs, Path(args.oracle2_dir))
    out_dir = Path(out_dir)
    q_p, ref_p, rev_p = out_dir / "questions.csv", out_dir / "reference.csv", out_dir / "review.csv"
    if args.step == "sample":
        if q_p.exists():
            raise SystemExit(f"{q_p} already exists; the sample is drawn once. Delete it only if nothing was answered.")
        pick = sample(by_run, args.n, args.seed)
        _write_csv(q_p, Q_COLS, [{"id": r["id"], "question": r["question"]} for r in pick])
        print(f"{sum(len(v) for v in by_run.values())} eligible questions; wrote {len(pick)} to {q_p}.\n"
              "Send questions.csv to Claude (it holds no model answers). Save the filled file as reference.csv.")
        return None
    if not ref_p.exists():
        raise SystemExit(f"{ref_p} not found: save Claude's filled sheet there first.")
    s = score(by_run, _read_csv(ref_p), _read_csv(rev_p) if rev_p.exists() else [])
    if s["to_review"]:
        _write_csv(rev_p, REVIEW_COLS, s["to_review"])
    L = report(s)
    print("\n".join(L))
    Path(docs_dir).mkdir(parents=True, exist_ok=True)
    (Path(docs_dir) / "MEDICAL_CHECK.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    return s


if __name__ == "__main__":
    main()
