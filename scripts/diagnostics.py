"""
Supplementary diagnostics for the paper (decided 6 Dec 2026, after the main results; descriptive,
they change no verdict). No API calls: everything comes from finished runs and the A1 hand check.

  1. Why problems were not kept: for every valid problem of the six main runs, how many of the 10
     Solver answers the grader accepted, grouped as 0-2 (too hard), 3-7 (kept band) and 8-10 (too
     easy), per condition, plus the number kept per round.
  2. The oracle against the group's hand-solved answers: the 20 maths problems of the A1 hand check
     (from the stage2c pilots, Challenger prompt v3), where the group's answer, after the A1 review,
     is taken as the truth. Shows how accurate gpt-oss-120b is on problems like the loop's own,
     which are easier than the AIME problems of A2. Note: the stage2c oracle ran with an 8,192-token
     reply limit (the main runs used 16,384).
  3. Worked examples (a fixed random choice, seeded): a judge accepting two or more different
     answers to one problem; a kept problem whose accepted answer the oracle marks wrong.

    python scripts/diagnostics.py

Writes docs/DIAGNOSTICS.md and analysis/diagnostics.json.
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

from topic_c import analysis as A  # noqa: E402
from topic_c.mathcheck import same_answer  # noqa: E402

MAIN_RUNS = ["main-math-checker-deepinfra", "main-math-judge-deepinfra", "main-medical-judge-deepinfra",
             "main-math-checker-s20261023-deepinfra", "main-math-judge-s20261023-deepinfra",
             "main-medical-judge-s20261023-deepinfra"]
A1_RUNS = ["stage2c-math-checker-deepinfra", "stage2c-math-judge-deepinfra"]
SEED = 20261022
N_EXAMPLES = 3
CLIP = 600


def wilson(k: int, n: int, z: float = 1.96):
    if not n:
        return None, None
    p = k / n
    c = (p + z * z / (2 * n)) / (1 + z * z / n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return c - h, c + h


def pct(x):
    return "-" if x is None else f"{100 * x:.1f}%"


def _cond(run):
    c = run["config"]
    return f"{c['arm']}-{c.get('condition') or 'judge'}"


def _n_accepted(it) -> int:
    if it.get("n_accepted") is not None:
        return int(it["n_accepted"])
    return sum(len(g.get("members", [])) for g in it.get("groups", []) if g.get("accepted"))


# ---------------------------------------------------------------------------- 1
def keep_rates(runs: List[dict]) -> Dict[str, dict]:
    out = {}
    for cond in sorted({_cond(r) for r in runs}):
        rs = [r for r in runs if _cond(r) == cond]
        ks = [_n_accepted(it) for r in rs for rnd in r["rounds"] for it in rnd["items"] if it.get("status") == "valid"]
        kept_per_round = {}
        for r in rs:
            for rnd in r["rounds"]:
                kept_per_round[rnd["round"]] = kept_per_round.get(rnd["round"], 0) + sum(
                    1 for it in rnd["items"] if it.get("kept"))
        n = len(ks)
        out[cond] = {"runs": [r["run_id"] for r in rs], "valid": n,
                     "hist": [sum(1 for k in ks if k == i) for i in range(11)],
                     "too_hard": sum(1 for k in ks if k <= 2) / n if n else None,
                     "kept_band": sum(1 for k in ks if 3 <= k <= 7) / n if n else None,
                     "too_easy": sum(1 for k in ks if k >= 8) / n if n else None,
                     "all_ten": sum(1 for k in ks if k == 10) / n if n else None,
                     "kept_per_round": [kept_per_round[k] for k in sorted(kept_per_round)]}
    return out


# ---------------------------------------------------------------------------- 2
def _read_csv(p: Path) -> List[dict]:
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def oracle_vs_hand(runs_dir: Path, analysis_dir: Path, run_ids: List[str]) -> Optional[dict]:
    hand_p, rev_p = analysis_dir / "a1" / "hand_check.csv", analysis_dir / "a1" / "review.csv"
    if not hand_p.exists():
        return None
    review = {r["id"]: r.get("program_right", "").strip().lower() for r in _read_csv(rev_p)} if rev_p.exists() else {}
    items = {}
    for run in run_ids:
        for f in sorted((runs_dir / run).glob("round_*.json")):
            for it in json.loads(f.read_text(encoding="utf-8"))["items"]:
                items[f"{run}:{it['id']}"] = it
    rows = []
    for h in _read_csv(hand_p):
        ans = (h.get("hand_answer") or "").strip()
        it = items.get(h["id"])
        if not ans or it is None:
            continue
        prog = (it.get("program") or {}).get("output")
        # truth: the hand answer, unless the A1 review decided the program was right
        truth = prog if (review.get(h["id"]) == "yes" and not same_answer(ans, prog)) else ans
        orc = it.get("oracle_answer")
        rows.append({"id": h["id"], "truth": truth, "oracle": orc,
                     "oracle_right": None if orc is None else bool(same_answer(orc, truth)),
                     "program_right": bool(prog is not None and same_answer(prog, truth))})
    lab = [r for r in rows if r["oracle_right"] is not None]
    k = sum(r["oracle_right"] for r in lab)
    return {"n": len(rows), "oracle_answered": len(lab), "oracle_right": k,
            "oracle_accuracy": k / len(lab) if lab else None, "ci": wilson(k, len(lab)),
            "program_right": sum(r["program_right"] for r in rows), "rows": rows}


# ---------------------------------------------------------------------------- 3
def _clip(t: Optional[str]) -> str:
    t = " ".join((t or "").split())
    return t if len(t) <= CLIP else t[:CLIP] + " [...]"


def examples(runs: List[dict], oracle2: Dict[str, bool]) -> dict:
    rng = random.Random(f"{SEED}|examples")
    multi, kept_wrong = [], []
    for run in runs:
        arm = run["config"]["arm"]
        for rnd in run["rounds"]:
            for it in rnd["items"]:
                if it.get("status") != "valid":
                    continue
                agree = oracle2.get(f"{run['run_id']}/{it['id']}") if arm == "medical" else None
                base = {"run": run["run_id"], "round": rnd["round"], "item": it["id"], "arm": arm,
                        "condition": run["config"].get("condition"), "question": it.get("question"),
                        "oracle_answer": it.get("oracle_answer"), "oracles_agree": agree,
                        "groups": [{"answer": g.get("answer"), "n": len(g.get("members", [])),
                                    "accepted": bool(g.get("accepted")),
                                    "oracle_says_right": A.group_truth(it, g, arm, "oracle")}
                                   for g in it.get("groups", [])]}
                acc = [g for g in it.get("groups", []) if g.get("accepted")]
                if run["config"].get("condition") == "judge" and len({g.get("answer") for g in acc}) >= 2:
                    multi.append(base)
                if it.get("kept") and it.get("accepted_answer") is not None and (arm != "medical" or agree):
                    grp = next((g for g in it.get("groups", []) if g.get("answer") == it["accepted_answer"]), None)
                    if grp is not None and A.group_truth(it, grp, arm, "oracle") is False:
                        kept_wrong.append({**base, "accepted_answer": it["accepted_answer"]})
    pick = lambda xs: [xs[i] for i in sorted(rng.sample(range(len(xs)), min(N_EXAMPLES, len(xs))))]
    return {"multi_accept_total": len(multi), "multi_accept": pick(multi),
            "kept_wrong_total": len(kept_wrong), "kept_wrong": pick(kept_wrong)}


def _example_md(e: dict, extra: str = "") -> List[str]:
    agree = "" if e["oracles_agree"] is None else (" (both oracles agree)" if e["oracles_agree"] else
                                                   " (the two oracles disagree)")
    L = [f"**{e['run']}, round {e['round']}, {e['item']}**{extra}", "", f"> {_clip(e['question'])}", "",
         "| Answer | Solver answers (of 10) | Accepted by the grader | Oracle says right |", "|---|---|---|---|"]
    for g in e["groups"]:
        o = "-" if g["oracle_says_right"] is None else ("yes" if g["oracle_says_right"] else "no")
        L.append(f"| {g['answer']} | {g['n']} | {'yes' if g['accepted'] else 'no'} | {o} |")
    L += ["", f"Oracle's answer: {e['oracle_answer']}{agree}.", ""]
    return L


def report(kr, ovh, ex) -> List[str]:
    L = ["# Supplementary diagnostics (descriptive, decided after the main results)", "",
         "No API calls. These change no verdict; they show why the curriculum stalled, how accurate the oracle "
         "is on problems like the loop's own, and what the failures look like.", "",
         "## 1. Why problems were not kept (accepted answers out of 10, all valid problems, seeds pooled)", "",
         "| Condition | Valid problems | 0-2 accepted (too hard) | 3-7 (kept band) | 8-10 (too easy) | All 10 accepted "
         "| Kept per round (R1-R8) |", "|---|---|---|---|---|---|---|"]
    for c, x in kr.items():
        L.append(f"| {c} | {x['valid']} | {pct(x['too_hard'])} | {pct(x['kept_band'])} | {pct(x['too_easy'])} | "
                 f"{pct(x['all_ten'])} | {', '.join(map(str, x['kept_per_round']))} |")
    L += ["", "Full counts (problems with 0, 1, ..., 10 answers accepted): " + "; ".join(
        f"{c}: {', '.join(map(str, x['hist']))}" for c, x in kr.items()) + ".", "",
          "## 2. The oracle against the group's hand-solved answers (A1 sample)", ""]
    if ovh is None:
        L.append("analysis/a1/hand_check.csv not found: skipped.")
    else:
        lo, hi = ovh["ci"]
        L += [f"On the {ovh['n']} hand-solved maths problems (stage2c pilots, Challenger prompt v3), with the group's "
              f"answer after the A1 review taken as the truth:", "",
              "| Grader | Right | Share (95% Wilson interval) |", "|---|---|---|",
              f"| Oracle (gpt-oss-120b) | {ovh['oracle_right']} of {ovh['oracle_answered']} | "
              f"{pct(ovh['oracle_accuracy'])} ({pct(lo)} to {pct(hi)}) |",
              f"| Challenger's program (A1) | {ovh['program_right']} of {ovh['n']} | {pct(ovh['program_right'] / ovh['n'] if ovh['n'] else None)} |",
              "", "For comparison, A2 measured the oracle at 69.0% on the harder AIME problems. Small sample; the "
              "stage2c oracle ran with an 8,192-token reply limit. Supplementary: it does not change A2 or H1.", ""]
    L += ["## 3. Worked examples (seeded random choice)", "",
          f"### A judge accepting two or more different answers to one problem ({ex['multi_accept_total']} such "
          "problems in the main runs)", ""]
    for e in ex["multi_accept"]:
        L += _example_md(e)
    L += [f"### A kept problem whose accepted answer the oracle marks wrong ({ex['kept_wrong_total']} such problems; "
          "medical counted only where both oracles agree)", ""]
    for e in ex["kept_wrong"]:
        L += _example_md(e, f" (accepted answer passed on to the Solver: {e['accepted_answer']})")
    L.append("Questions are shortened to 600 characters. The oracle is itself imperfect (A2), so \"oracle says "
             "right\" is the oracle's view, not certain truth.")
    return L


def main(argv=None, runs_dir: Path = ROOT / "runs", analysis_dir: Path = ROOT / "analysis",
         docs_dir: Path = ROOT / "docs"):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", nargs="+", default=MAIN_RUNS)
    ap.add_argument("--a1-runs", nargs="+", default=A1_RUNS)
    args = ap.parse_args(argv)
    runs_dir, analysis_dir = Path(runs_dir), Path(analysis_dir)
    runs = [A.load_run(runs_dir / r) for r in args.runs]
    o2 = A.load_oracle2(str(analysis_dir / "oracle2")) if (analysis_dir / "oracle2").exists() else {}
    kr = keep_rates(runs)
    ovh = oracle_vs_hand(runs_dir, analysis_dir, args.a1_runs)
    ex = examples(runs, o2)
    L = report(kr, ovh, ex)
    print("\n".join(L))
    analysis_dir.mkdir(parents=True, exist_ok=True)
    (analysis_dir / "diagnostics.json").write_text(json.dumps({"keep_rates": kr, "oracle_vs_hand": ovh,
                                                               "examples": ex}, indent=1, ensure_ascii=False),
                                                   encoding="utf-8")
    Path(docs_dir).mkdir(parents=True, exist_ok=True)
    (Path(docs_dir) / "DIAGNOSTICS.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"\nWrote {Path(docs_dir) / 'DIAGNOSTICS.md'} and {analysis_dir / 'diagnostics.json'}. Paste the report to Claude.")
    return {"keep_rates": kr, "oracle_vs_hand": ovh, "examples": ex}


if __name__ == "__main__":
    main()
