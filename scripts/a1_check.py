"""
Stage 3, A1: does the Challenger's Python program give the right answer to its own math problem?
(decision record, untested points: A1). No API calls: it reads problems the Challenger already
wrote in finished math runs (default: the two stage2c pilots, Challenger prompt v3, the same
prompt, model and settings as the main experiment).

Pass rule (recorded): at least 80% of programs run, and at least 90% of the hand-checked sample
gives the right answer to the problem as written. Also reported (descriptive): how often the
program's answer matches the oracle (gpt-oss-120b) and the Challenger's own boxed answer.

Three steps:

1. Make the hand-check sheet (a fixed random sample; the program's answer is NOT shown, so the
   person solving is not influenced by it):
       python scripts/a1_check.py sample
   -> analysis/a1/hand_check.csv  (fill in the column hand_answer; leave it blank if you cannot
      solve a problem, and it is left out of the count)
2. Compare:
       python scripts/a1_check.py score
   Where your answer and the program's differ, the problem goes to analysis/a1/review.csv with
   the program, its answer and the oracle's answer. A second group member decides who is right
   and writes yes or no in program_right.
3. Run score again: the final A1 result, written to docs/STAGE3_A1.md and analysis/a1/a1.json.

Options: --runs RUN_ID ... (math runs to draw from), --n 20 (sample size), --seed.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import sys
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from topic_c import parsing  # noqa: E402
from topic_c.mathcheck import same_answer  # noqa: E402

DEFAULT_RUNS = ["stage2c-math-checker-deepinfra", "stage2c-math-judge-deepinfra"]
SEED = 20261022
HAND_COLS = ["id", "question", "hand_answer", "solved_by", "notes"]
REVIEW_COLS = ["id", "question", "hand_answer", "program_answer", "oracle_answer", "challenger_boxed",
               "program", "program_right", "decided_by", "notes"]


def _programs_from_log(log_path: Path) -> Dict[str, Optional[str]]:
    out = {}
    if log_path.exists():
        for line in log_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                out[r.get("record_id")] = parsing.extract_tag(r.get("response_text"), "python")
    return out


def collect(run_ids: List[str], runs_dir: Path = ROOT / "runs", log_dir: Path = ROOT / "logs") -> List[dict]:
    """Every problem the Challenger wrote with a question and a program (cut-off and empty replies
    have neither and are not programs, so they are left out)."""
    rows = []
    for run in run_ids:
        d = runs_dir / run
        files = sorted(d.glob("round_*.json"))
        if not files:
            raise SystemExit(f"No rounds found in {d}.")
        progs = _programs_from_log(log_dir / f"{run}.jsonl")
        for f in files:
            res = json.loads(f.read_text(encoding="utf-8"))
            for it in res["items"]:
                prog = it.get("program")
                if not it.get("question") or prog is None:
                    continue
                code = progs.get(it.get("challenger_record"))
                if not code:
                    continue
                rows.append({"id": f"{run}:{it['id']}", "run": run, "round": res["round"],
                             "question": it["question"], "program_ok": bool(prog["ok"]),
                             "program_answer": prog["output"] if prog["ok"] else None,
                             "program_error": prog.get("error"), "program": code,
                             "challenger_boxed": it.get("boxed"), "oracle_answer": it.get("oracle_answer"),
                             "status": it.get("status")})
    return rows


def _read_csv(path: Path) -> List[dict]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _write_csv(path: Path, cols: List[str], rows: List[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def sample(rows: List[dict], n: int, seed: int) -> List[dict]:
    ran = sorted([r for r in rows if r["program_ok"]], key=lambda r: r["id"])
    return random.Random(seed).sample(ran, min(n, len(ran)))


def pct(x: Optional[float]) -> str:
    return "-" if x is None else f"{100 * x:.1f}%"


def score(rows: List[dict], hand: List[dict], review: Optional[List[dict]]):
    by_id = {r["id"]: r for r in rows}
    ran = [r for r in rows if r["program_ok"]]
    run_rate = len(ran) / len(rows) if rows else None
    decided = {r["id"]: r.get("program_right", "").strip().lower() for r in (review or [])}
    checked, mismatches, pending = [], [], []
    for h in hand:
        ans = (h.get("hand_answer") or "").strip()
        if not ans:
            continue
        r = by_id.get(h["id"])
        if r is None:
            raise SystemExit(f"{h['id']} in hand_check.csv is not in the runs. Was the sheet made from other runs?")
        if same_answer(ans, r["program_answer"]):
            checked.append(True)
            continue
        d = decided.get(h["id"], "")
        if d in ("yes", "no"):
            checked.append(d == "yes")
        else:
            pending.append(h["id"])
        prev = next((x for x in (review or []) if x.get("id") == h["id"]), {})
        mismatches.append({**r, "hand_answer": ans, "program_right": decided.get(h["id"], ""),
                           "decided_by": prev.get("decided_by", ""), "notes": prev.get("notes", "")})
    hand_acc = sum(checked) / len(checked) if checked and not pending else None
    lab = [r for r in ran if r["oracle_answer"] is not None]
    oracle_agree = sum(same_answer(r["program_answer"], r["oracle_answer"]) for r in lab) / len(lab) if lab else None
    boxed = [r for r in ran if r["challenger_boxed"] is not None]
    boxed_agree = (sum(same_answer(r["program_answer"], r["challenger_boxed"]) for r in boxed) / len(boxed)
                   if boxed else None)
    return {"programs": len(rows), "programs_ran": len(ran), "run_rate": run_rate,
            "hand_checked": len(checked) + len(pending), "hand_decided": len(checked), "pending_review": pending,
            "hand_accuracy": hand_acc, "mismatches": mismatches,
            "oracle_labelled": len(lab), "program_agrees_with_oracle": oracle_agree,
            "program_agrees_with_boxed": boxed_agree,
            "pass_run_rate": run_rate is not None and run_rate >= 0.80,
            "pass_hand": hand_acc is not None and hand_acc >= 0.90}


def report(s: dict, runs: List[str]) -> List[str]:
    done = not s["pending_review"] and s["hand_accuracy"] is not None
    lines = ["# Stage 3, A1: does the Challenger's program give the right answer?", "",
             f"Runs: {', '.join(runs)}. No API calls; problems already written by the Challenger.", "",
             "| Check | Result | Rule | Pass? |", "|---|---|---|---|",
             f"| Programs that ran | {s['programs_ran']} of {s['programs']} ({pct(s['run_rate'])}) | at least 80% | "
             f"{'yes' if s['pass_run_rate'] else 'NO'} |",
             f"| Hand-checked sample: program right | "
             + (f"{pct(s['hand_accuracy'])} of {s['hand_decided']}" if done else
                f"waiting: {len(s['pending_review'])} of {s['hand_checked']} need review") +
             f" | at least 90% | {('yes' if s['pass_hand'] else 'NO') if done else '-'} |", "",
             f"Descriptive: the program's answer matches the oracle (gpt-oss-120b) on "
             f"{pct(s['program_agrees_with_oracle'])} of {s['oracle_labelled']} programs that ran and have an oracle "
             f"answer, and the Challenger's own boxed answer on {pct(s['program_agrees_with_boxed'])}.", ""]
    if done:
        ok = s["pass_run_rate"] and s["pass_hand"]
        lines.append(f"**A1 overall: {'PASS' if ok else 'FAIL'}.**" + ("" if ok else
                     " Recorded consequence: treat the checker condition as \"program-checked\", not \"verified\"."))
    else:
        lines.append("**A1 not finished:** fill in program_right in analysis/a1/review.csv, then run score again.")
    return lines


def main(argv=None, runs_dir: Path = ROOT / "runs", log_dir: Path = ROOT / "logs",
         out_dir: Path = ROOT / "analysis" / "a1", docs_dir: Path = ROOT / "docs"):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["sample", "score"])
    ap.add_argument("--runs", nargs="+", default=DEFAULT_RUNS)
    ap.add_argument("--n", type=int, default=20, help="hand-check sample size (default 20)")
    ap.add_argument("--seed", type=int, default=SEED)
    args = ap.parse_args(argv)
    rows = collect(args.runs, runs_dir, log_dir)
    hand_path, review_path = out_dir / "hand_check.csv", out_dir / "review.csv"
    if args.step == "sample":
        if hand_path.exists():
            raise SystemExit(f"{hand_path} already exists; it is not overwritten (delete it yourself to start again).")
        pick = sample(rows, args.n, args.seed)
        _write_csv(hand_path, HAND_COLS, [{"id": r["id"], "question": r["question"]} for r in pick])
        print(f"A1: {len(rows)} programs in {len(args.runs)} runs, {sum(r['program_ok'] for r in rows)} ran. "
              f"Hand-check sheet with {len(pick)} problems: {hand_path}")
        return None
    if not hand_path.exists():
        raise SystemExit("Run the sample step first.")
    review = _read_csv(review_path) if review_path.exists() else None
    s = score(rows, _read_csv(hand_path), review)
    if s["mismatches"]:
        _write_csv(review_path, REVIEW_COLS, s["mismatches"])
    lines = report(s, args.runs)
    print("\n".join(lines))
    if s["mismatches"]:
        print(f"\n{len(s['mismatches'])} problem(s) where the hand answer and the program differ: {review_path}")
    if not s["pending_review"] and s["hand_accuracy"] is not None:
        docs_dir.mkdir(parents=True, exist_ok=True)
        (docs_dir / "STAGE3_A1.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        data = {k: v for k, v in s.items() if k != "mismatches"}
        data["mismatch_ids"] = [m["id"] for m in s["mismatches"]]
        (out_dir / "a1.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
        print(f"\nWrote {docs_dir / 'STAGE3_A1.md'} and {out_dir / 'a1.json'}. Paste the report to Claude.")
    return s


if __name__ == "__main__":
    main()
