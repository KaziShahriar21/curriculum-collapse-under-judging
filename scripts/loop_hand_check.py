"""
Hand check of the oracle on the loop's OWN maths problems (decision record row 48; decided
7 Dec 2026, after the main results, so supplementary: it changes no verdict). No API calls.

A2 tested the oracle (gpt-oss-120b) on hard AIME problems, but the loop generated much easier
problems. This check measures how often the oracle (and the Challenger's program and boxed answer)
is right on a random sample of valid problems from the four main maths runs, with the group's
hand-solved answers (after review) as the truth, and how the judge's labels look against that truth.

Sample: --n problems (default 40), the same number from each of the four main maths runs, drawn at
random with a fixed seed from the valid problems that have an oracle answer.

1. Make the sheet (only the problem text is shown: no oracle, program or Solver answers):
       python scripts/loop_hand_check.py sample
   -> analysis/loop_hand/hand_check.csv: fill in hand_answer (blank if you cannot solve it) and
      solved_by. Solve by hand, without AI tools or looking the problem up.
2. Compare:
       python scripts/loop_hand_check.py score
   Problems where the hand answer differs from the oracle or from the program go to
   analysis/loop_hand/review.csv. A second member works out the right answer and writes it in
   final_answer (and decided_by), or 'unclear' to leave the problem out. Then run score again.
3. The final report: docs/LOOP_HAND_CHECK.md and analysis/loop_hand/loop_hand.json.

Excel note: if Excel saves the CSV in its older format, the script still reads it.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from topic_c.mathcheck import same_answer  # noqa: E402

MATH_RUNS = ["main-math-checker-deepinfra", "main-math-judge-deepinfra",
             "main-math-checker-s20261023-deepinfra", "main-math-judge-s20261023-deepinfra"]
SEED = 20261207
HAND_COLS = ["id", "question", "hand_answer", "solved_by", "notes"]
REVIEW_COLS = ["id", "question", "hand_answer", "oracle_answer", "program_answer", "challenger_boxed",
               "final_answer", "decided_by", "notes"]


def wilson(k: int, n: int, z: float = 1.96):
    if not n:
        return None, None
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return c - h, c + h


def pct(x):
    return "-" if x is None else f"{100 * x:.1f}%"


def _read_csv(path: Path) -> List[dict]:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "cp1252"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    return list(csv.DictReader(text.splitlines()))


def _write_csv(path: Path, cols: List[str], rows: List[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def collect(runs_dir: Path, run_ids: List[str]) -> Dict[str, List[dict]]:
    out = {}
    for run in run_ids:
        d = runs_dir / run
        cfg = json.loads((d / "config.json").read_text(encoding="utf-8"))
        rows = []
        for f in sorted(d.glob("round_*.json")):
            res = json.loads(f.read_text(encoding="utf-8"))
            for it in res["items"]:
                if it.get("status") != "valid" or it.get("oracle_answer") is None:
                    continue
                prog = it.get("program") or {}
                rows.append({"id": f"{run}:{it['id']}", "run": run, "condition": cfg.get("condition"),
                             "round": res["round"], "question": it.get("question"),
                             "oracle_answer": it["oracle_answer"],
                             "program_answer": prog.get("output") if prog.get("ok") else None,
                             "challenger_boxed": it.get("boxed"), "kept": bool(it.get("kept")),
                             "groups": [{"answer": g.get("answer"), "n": len(g.get("members", [])),
                                         "accepted": bool(g.get("accepted"))} for g in it.get("groups", [])]})
        out[run] = sorted(rows, key=lambda r: r["id"])
    return out


def sample(by_run: Dict[str, List[dict]], n: int, seed: int) -> List[dict]:
    per = n // len(by_run)
    rng = random.Random(seed)
    pick = []
    for run in sorted(by_run):
        rows = by_run[run]
        pick += rng.sample(rows, min(per, len(rows)))
    return pick


def score(by_run: Dict[str, List[dict]], hand: List[dict], review: List[dict]) -> dict:
    items = {r["id"]: r for rows in by_run.values() for r in rows}
    rev = {r["id"]: r for r in review}
    rows, pending, to_review = [], [], []
    unclear = []
    for h in hand:
        ans = (h.get("hand_answer") or "").strip()
        if not ans:
            continue
        it = items.get(h["id"])
        if it is None:
            raise SystemExit(f"{h['id']} is not in the runs. Was the sheet made from other runs?")
        agrees = same_answer(ans, it["oracle_answer"]) and (it["program_answer"] is None
                                                             or same_answer(ans, it["program_answer"]))
        final = (rev.get(h["id"], {}).get("final_answer") or "").strip()
        if not agrees:
            prev = rev.get(h["id"], {})
            to_review.append({**it, "hand_answer": ans, "final_answer": final,
                              "decided_by": prev.get("decided_by", ""), "notes": prev.get("notes", "")})
            if not final:
                pending.append(h["id"])
                continue
            if final.lower() == "unclear":                 # reviewer could not decide: left out, counted
                unclear.append(h["id"])
                continue
        truth = final or ans
        groups = it["groups"]
        judged = [g for g in groups]
        rows.append({"id": it["id"], "run": it["run"], "condition": it["condition"], "truth": truth,
                     "oracle_right": bool(same_answer(it["oracle_answer"], truth)),
                     "program_right": None if it["program_answer"] is None else bool(same_answer(it["program_answer"], truth)),
                     "boxed_right": None if it["challenger_boxed"] is None else bool(same_answer(it["challenger_boxed"], truth)),
                     "grader_correct_vs_human": [g["accepted"] == bool(same_answer(g["answer"], truth)) for g in judged],
                     "grader_correct_vs_oracle": [g["accepted"] == bool(same_answer(g["answer"], it["oracle_answer"]))
                                                  for g in judged],
                     # the checker's decision re-made with the corrected matcher (row 47): does the
                     # answer match the program's output? Shows how much of the checker's error was the bug.
                     "checker_fixed_vs_human": ([bool(same_answer(g["answer"], it["program_answer"]))
                                                 == bool(same_answer(g["answer"], truth)) for g in judged]
                                                if it["condition"] == "checker" and it["program_answer"] is not None
                                                else []),
                     "checker_changed_by_fix": ([g["accepted"] != bool(same_answer(g["answer"], it["program_answer"]))
                                                 for g in judged]
                                                if it["condition"] == "checker" and it["program_answer"] is not None
                                                else [])})

    def acc(key, sub):
        vals = [r[key] for r in sub if r[key] is not None]
        k = sum(vals)
        return {"right": k, "n": len(vals), "share": k / len(vals) if vals else None, "ci": wilson(k, len(vals))}

    def label(sub, key):
        vals = [v for r in sub for v in r[key]]
        return {"right": sum(vals), "n": len(vals), "share": sum(vals) / len(vals) if vals else None}

    out = {"answered": len(rows) + len(pending) + len(unclear), "decided": len(rows), "pending": pending,
           "unclear": unclear, "to_review": to_review,
           "oracle": acc("oracle_right", rows), "program": acc("program_right", rows),
           "boxed": acc("boxed_right", rows), "by_condition": {}}
    for cond in ("checker", "judge"):
        sub = [r for r in rows if r["condition"] == cond]
        out["by_condition"][cond] = {"problems": len(sub), "oracle": acc("oracle_right", sub),
                                     "grader_vs_human": label(sub, "grader_correct_vs_human"),
                                     "grader_vs_oracle": label(sub, "grader_correct_vs_oracle"),
                                     "checker_fixed_vs_human": label(sub, "checker_fixed_vs_human"),
                                     "checker_changed_by_fix": label(sub, "checker_changed_by_fix")}
    return out


def report(s: dict) -> List[str]:
    done = not s["pending"]
    o, p, b = s["oracle"], s["program"], s["boxed"]
    L = ["# Hand check of the oracle on the loop's own maths problems (row 48, supplementary)", "",
         "Random sample from the four main maths runs, solved by hand by group members without seeing any model's "
         "answer; disagreements decided by a second member. Decided after the main results: no verdict changes. "
         "For comparison, A2 found the oracle right on 69.0% of hard AIME problems.", ""]
    if not done:
        L.append(f"**Not finished:** {len(s['pending'])} of {s['answered']} answered problems need a final_answer in "
                 "analysis/loop_hand/review.csv.")
        return L
    if s.get("unclear"):
        L += [f"{len(s['unclear'])} problem(s) left out: the reviewer marked them unclear ({', '.join(s['unclear'])}).", ""]
    L += ["| Source of the answer | Right | Share (95% Wilson interval) |", "|---|---|---|",
          f"| Oracle (gpt-oss-120b) | {o['right']} of {o['n']} | {pct(o['share'])} ({pct(o['ci'][0])} to {pct(o['ci'][1])}) |",
          f"| Challenger's program | {p['right']} of {p['n']} | {pct(p['share'])} ({pct(p['ci'][0])} to {pct(p['ci'][1])}) |",
          f"| Challenger's own boxed answer | {b['right']} of {b['n']} | {pct(b['share'])} ({pct(b['ci'][0])} to {pct(b['ci'][1])}) |",
          "", "Grader labels on these problems (answer groups whose accept/reject decision is right), against the "
          "hand-checked truth and against the oracle:", "",
          "| Condition | Problems | Grader right vs hand truth | Grader right vs oracle |", "|---|---|---|---|"]
    for cond, x in s["by_condition"].items():
        gh, go = x["grader_vs_human"], x["grader_vs_oracle"]
        L.append(f"| maths {cond} | {x['problems']} | {gh['right']} of {gh['n']} ({pct(gh['share'])}) | "
                 f"{go['right']} of {go['n']} ({pct(go['share'])}) |")
    c = s["by_condition"].get("checker", {})
    cf, cc = c.get("checker_fixed_vs_human"), c.get("checker_changed_by_fix")
    if cf and cf["n"]:
        L += ["", f"Checker decisions as the loop made them (with the old matcher) vs re-made with the corrected "
                  f"matcher (row 47): {cc['right']} of {cc['n']} answer-group decisions change; re-made decisions are "
                  f"right vs hand truth on {cf['right']} of {cf['n']} ({pct(cf['share'])})."]
    L += ["", "Answers are compared with the project's answer matcher (after the row 47 fix)."]
    return L


def main(argv=None, runs_dir: Path = ROOT / "runs", out_dir: Path = ROOT / "analysis" / "loop_hand",
         docs_dir: Path = ROOT / "docs"):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["sample", "score"])
    ap.add_argument("--runs", nargs="+", default=MATH_RUNS)
    ap.add_argument("--n", type=int, default=40)
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args(argv)
    by_run = collect(Path(runs_dir), args.runs)
    hand_p, rev_p = Path(out_dir) / "hand_check.csv", Path(out_dir) / "review.csv"
    if args.step == "sample":
        if hand_p.exists():
            raise SystemExit(f"{hand_p} already exists; it is not overwritten (delete it yourself to start again).")
        pick = sample(by_run, args.n, args.seed)
        _write_csv(hand_p, HAND_COLS, [{"id": r["id"], "question": r["question"]} for r in pick])
        print(f"Loop hand check: {sum(len(v) for v in by_run.values())} eligible problems in {len(by_run)} runs; "
              f"sheet with {len(pick)} problems: {hand_p}")
        return None
    if not hand_p.exists():
        raise SystemExit("Run the sample step first.")
    s = score(by_run, _read_csv(hand_p), _read_csv(rev_p) if rev_p.exists() else [])
    if s["to_review"]:
        _write_csv(rev_p, REVIEW_COLS, s["to_review"])
    L = report(s)
    print("\n".join(L))
    if s["to_review"]:
        print(f"\n{len(s['to_review'])} problem(s) for review: {rev_p}")
    if not s["pending"]:
        docs = Path(docs_dir)
        docs.mkdir(parents=True, exist_ok=True)
        (docs / "LOOP_HAND_CHECK.md").write_text("\n".join(L) + "\n", encoding="utf-8")
        data = {k: v for k, v in s.items() if k != "to_review"}
        (Path(out_dir) / "loop_hand.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
        print(f"\nWrote {docs / 'LOOP_HAND_CHECK.md'}. Paste the report to Claude.")
    return s


if __name__ == "__main__":
    main()
