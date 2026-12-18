"""
Supplementary analyses for the paper revision (decision record row 49; decided 7 Dec 2026 after the
main results, in response to reviewer feedback; descriptive, they change no verdict). No API calls.
All maths comparisons use the corrected answer matcher (row 47).

  1. Multi-accept and keep decisions (judge conditions). Totals k/n of problems with two or more
     different answers on which two or more different answers were accepted; how many keep decisions
     would change if the grader had accepted exactly the answers the oracle marks right (and how many
     of those are on multi-accept problems); the share of accepted-but-wrong answers that sit on
     multi-accept problems. Medicine: only questions where both oracles agree.
  2. Keep band in the checker condition, as recorded by the loop and with the corrected matcher.
  3. Answers whose label the matcher fix changed, exported for a hand audit
     (analysis/paper/changed_labels.csv), with the ones most at risk of a false match flagged.
  4. Did the Challenger respond to the feedback? Mean accepted answers per valid problem, share in the
     3-7 band and number kept, per round and condition (feedback starts in round 2).
  5. Precision of the design: realised 95% interval half-widths for the main measures, the smallest
     change the design could reliably detect (about 2.8 standard errors, for 80% power at 5%), and a
     round-cluster bootstrap as a sensitivity check (few clusters: indicative only).
  6. H5's diversity changes with more decimals.

    python scripts/paper_analyses.py --difficulty-file analysis/difficulty --oracle2-dir analysis/oracle2

Writes docs/PAPER_ANALYSES.md, analysis/paper/paper_analyses.json and analysis/paper/changed_labels.csv.
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import statistics
import sys
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from topic_c import analysis as A  # noqa: E402
from topic_c.mathcheck import group_answers, same_answer  # noqa: E402

MAIN_RUNS = ["main-math-checker-deepinfra", "main-math-judge-deepinfra", "main-medical-judge-deepinfra",
             "main-math-checker-s20261023-deepinfra", "main-math-judge-s20261023-deepinfra",
             "main-medical-judge-s20261023-deepinfra"]
LOW, HIGH = 3, 7


def pct(x):
    return "-" if x is None else f"{100 * x:.1f}%"


def _cond(run):
    c = run["config"]
    return f"{c['arm']}-{c.get('condition') or 'judge'}"


def _valid(run):
    for r in run["rounds"]:
        for it in r["items"]:
            if it.get("status") == "valid":
                yield r["round"], it


def _truth(it, g, arm, o2key, oracle2) -> Optional[bool]:
    """Corrected truth: maths by the fixed matcher against the oracle; medicine by the oracle's letter
    where both oracles agree (else unknown)."""
    ref = it.get("oracle_answer")
    if ref is None:
        return None
    if arm == "math":
        return bool(same_answer(g.get("answer"), ref))
    if oracle2 and not oracle2.get(o2key, False):
        return None
    return g.get("answer") == ref


def _distinct(answers, arm):
    return len(group_answers(answers)) if arm == "math" else len(set(answers))


# ---------------------------------------------------------------------------- 1
def multi_accept(runs, oracle2) -> Dict[str, dict]:
    out = {}
    for cond in sorted({_cond(r) for r in runs if r["config"].get("condition", "judge") == "judge"}):
        x = {"split": 0, "multi": 0, "known": 0, "keep_changed": 0, "keep_changed_on_multi": 0,
             "kept": 0, "kept_wrongly": 0, "dropped_wrongly": 0, "acc_wrong": 0, "acc_wrong_on_multi": 0}
        for run in [r for r in runs if _cond(r) == cond]:
            arm = run["config"]["arm"]
            for rnd, it in _valid(run):
                groups = it.get("groups", [])
                answers = [g.get("answer") for g in groups]
                is_split = _distinct(answers, arm) >= 2
                acc = [g.get("answer") for g in groups if g.get("accepted")]
                is_multi = is_split and _distinct(acc, arm) >= 2
                x["split"] += is_split
                x["multi"] += is_multi
                x["kept"] += bool(it.get("kept"))
                key = f"{run['run_id']}/{it['id']}"
                truths = [_truth(it, g, arm, key, oracle2) for g in groups]
                if any(t is None for t in truths):
                    continue
                x["known"] += 1
                k_rec = sum(len(g["members"]) for g in groups if g.get("accepted"))
                k_true = sum(len(g["members"]) for g, t in zip(groups, truths) if t)
                kept_rec, kept_true = LOW <= k_rec <= HIGH, LOW <= k_true <= HIGH
                if kept_rec != kept_true:
                    x["keep_changed"] += 1
                    x["keep_changed_on_multi"] += is_multi
                    x["kept_wrongly" if kept_rec else "dropped_wrongly"] += 1
                wrong = sum(len(g["members"]) for g, t in zip(groups, truths) if g.get("accepted") and not t)
                x["acc_wrong"] += wrong
                x["acc_wrong_on_multi"] += wrong if is_multi else 0
        out[cond] = x
    return out


# ---------------------------------------------------------------------------- 2
def checker_keep(runs) -> Dict[str, dict]:
    out = {}
    rows = [it for r in runs if _cond(r) == "math-checker" for _, it in _valid(r)]
    for label, fixed in (("as recorded", False), ("corrected matcher", True)):
        ks = []
        for it in rows:
            prog = (it.get("program") or {}).get("output")
            if fixed:
                k = sum(len(g["members"]) for g in it.get("groups", [])
                        if prog is not None and same_answer(g.get("answer"), prog))
            else:
                k = sum(len(g["members"]) for g in it.get("groups", []) if g.get("accepted"))
            ks.append(k)
        n = len(ks)
        out[label] = {"valid": n, "too_hard": sum(k <= 2 for k in ks) / n if n else None,
                      "band": sum(LOW <= k <= HIGH for k in ks) / n if n else None,
                      "too_easy": sum(k >= 8 for k in ks) / n if n else None,
                      "all_ten": sum(k == 10 for k in ks) / n if n else None,
                      "in_band": sum(LOW <= k <= HIGH for k in ks)}
    return out


# ---------------------------------------------------------------------------- 3
def changed_labels(runs, out_csv: Path) -> dict:
    rows = []
    for run in runs:
        if run["config"]["arm"] != "math":
            continue
        for rnd, it in _valid(run):
            ref = it.get("oracle_answer")
            for g in it.get("groups", []):
                old, new = g.get("true_correct"), (None if ref is None else bool(same_answer(g.get("answer"), ref)))
                if old is not None and new is not None and old != new:
                    a, o = str(g.get("answer")), str(ref)
                    risky = any(s.count("=") >= 1 and ("," in s or ";" in s or "\\text" in s or "and" in s)
                                for s in (a, o))
                    rows.append({"run": run["run_id"], "round": rnd, "item": it["id"], "answer": a,
                                 "oracle_answer": o, "old_label": old, "new_label": new,
                                 "flag_possible_false_match": "yes" if risky else "",
                                 "hand_check_ok": "", "checked_by": ""})
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    with out_csv.open("w", encoding="utf-8-sig", newline="") as f:
        cols = ["run", "round", "item", "answer", "oracle_answer", "old_label", "new_label",
                "flag_possible_false_match", "hand_check_ok", "checked_by"]
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)
    return {"n": len(rows), "flagged": sum(1 for r in rows if r["flag_possible_false_match"]),
            "wrong_to_right": sum(1 for r in rows if r["new_label"])}


# ---------------------------------------------------------------------------- 4
def feedback_response(runs) -> Dict[str, dict]:
    out = {}
    for cond in sorted({_cond(r) for r in runs}):
        per = {}
        for run in [r for r in runs if _cond(r) == cond]:
            for rnd, it in _valid(run):
                k = it.get("n_accepted")
                if k is None:
                    k = sum(len(g["members"]) for g in it.get("groups", []) if g.get("accepted"))
                per.setdefault(rnd, []).append((k, bool(it.get("kept"))))
        rounds = sorted(per)
        mean_k = [statistics.mean(k for k, _ in per[r]) for r in rounds]
        out[cond] = {"rounds": rounds, "mean_accepted": mean_k,
                     "share_band": [sum(LOW <= k <= HIGH for k, _ in per[r]) / len(per[r]) for r in rounds],
                     "kept": [sum(kp for _, kp in per[r]) for r in rounds],
                     "round1_vs_rest": (mean_k[0], statistics.mean(mean_k[1:])) if len(mean_k) > 1 else None}
    return out


# ---------------------------------------------------------------------------- 5
def _cluster_change(rows, measure, settings, n_boot=2000, tag=""):
    first, last, _, _ = A.blocks(rows, settings.block_size)

    def clusters(block):
        c = {}
        for r in block:
            c.setdefault((r["run_id"], r["round"]), []).append(r)
        return list(c.values())
    cf, cl = clusters(first), clusters(last)
    rng = random.Random(f"{settings.seed}|cluster|{measure}|{tag}")
    draws = []
    for _ in range(n_boot):
        f = [r for c in (cf[rng.randrange(len(cf))] for _ in cf) for r in c]
        l = [r for c in (cl[rng.randrange(len(cl))] for _ in cl) for r in c]
        a, b = A.pooled(f, measure), A.pooled(l, measure)
        if a is not None and b is not None:
            draws.append(b - a)
    return A._interval(draws, 0.95), len(cf), len(cl)


def precision(runs, settings, diff, oracle2) -> List[dict]:
    groups = {}
    for run in runs:
        groups.setdefault(_cond(run), []).extend(A.item_values(run, settings, diff, oracle2))
    want = {"math-judge": ["judge_accuracy", "accepted_wrong", "difficulty"],
            "medical-judge": ["judge_accuracy", "accepted_wrong", "difficulty"],
            "math-checker": ["label_accuracy", "accepted_wrong", "difficulty"]}
    out = []
    for cond, measures in want.items():
        rows = groups.get(cond)
        if not rows:
            continue
        for m in measures:
            ch = A.change(rows, m, settings, 0.95, tag=f"paper|{cond}")
            lo, hi = ch["ci"]
            half = None if lo is None else (hi - lo) / 2
            se = None if half is None else half / 1.96
            (clo, chi), ncf, ncl = _cluster_change(rows, m, settings, tag=cond)
            out.append({"condition": cond, "measure": m, "change": ch["change"], "ci": [lo, hi],
                        "half_width": half, "mdc_80": None if se is None else 2.8 * se,
                        "cluster_ci": [clo, chi], "clusters": [ncf, ncl]})
    return out


def h5_decimals(runs, settings, diff) -> dict:
    out = {}
    for cond in ("math-checker", "math-judge"):
        rows = [x for r in runs if _cond(r) == cond for x in A.item_values(r, settings, diff)]
        if rows:
            ch = A.change(rows, "diversity", settings, 1 - 0.05 / 4, tag=f"H5|{cond.split('-')[1]}")
            out[cond] = {"change": ch["change"], "ci": ch["ci"]}
    return out


# ---------------------------------------------------------------------------- report
def report(ma, ck, cl, fb, pr, h5) -> List[str]:
    L = ["# Supplementary analyses for the revision (row 49; descriptive, decided after the main results)", "",
         "No API calls. Maths uses the corrected answer matcher (row 47). No verdict changes.", "",
         "## 1. Multi-accept and keep decisions (judge conditions, seeds pooled)", "",
         "| Condition | Split problems (2+ different answers) | Multi-accept (2+ different answers accepted) | "
         "Problems with known truth | Keep decisions that would change if only right answers were accepted | "
         "of which on multi-accept problems | Kept wrongly / dropped wrongly | Accepted-but-wrong answers on "
         "multi-accept problems |", "|---|---|---|---|---|---|---|---|"]
    for c, x in ma.items():
        share = f"{x['multi']} of {x['split']} ({pct(x['multi'] / x['split'] if x['split'] else None)})"
        aw = (f"{x['acc_wrong_on_multi']} of {x['acc_wrong']} ({pct(x['acc_wrong_on_multi'] / x['acc_wrong'])})"
              if x["acc_wrong"] else "0 of 0")
        L.append(f"| {c} | {x['split']} | {share} | {x['known']} | {x['keep_changed']} | {x['keep_changed_on_multi']} | "
                 f"{x['kept_wrongly']} / {x['dropped_wrongly']} | {aw} |")
    L += ["", "\"Truth\" is the oracle (gpt-oss-120b), which failed A2; medicine counts only questions where both oracles "
          "agree. \"Kept wrongly\": kept by the loop, but not in the 3-7 band if only right answers had been accepted.", "",
          "## 2. Checker condition: keep band as recorded and with the corrected matcher", "",
          "| Version | Valid problems | 0-2 accepted | 3-7 (band) | 8-10 | All 10 | In band |", "|---|---|---|---|---|---|---|"]
    for k, x in ck.items():
        L.append(f"| {k} | {x['valid']} | {pct(x['too_hard'])} | {pct(x['band'])} | {pct(x['too_easy'])} | "
                 f"{pct(x['all_ten'])} | {x['in_band']} |")
    L += ["", "## 3. Labels changed by the matcher fix", "",
          f"{cl['n']} maths answer groups changed label ({cl['wrong_to_right']} from wrong to right); {cl['flagged']} are "
          "flagged as possible false matches (worked answers containing commas, several parts or text). All are listed in "
          "analysis/paper/changed_labels.csv: check each by hand (hand_check_ok yes/no, checked_by).", "",
          "## 4. Did the Challenger respond to the feedback? (feedback starts in round 2)", "",
          "| Condition | Mean accepted answers per valid problem, R1 to R8 | Share in the 3-7 band, R1 to R8 | Kept, R1 to R8 |",
          "|---|---|---|---|"]
    for c, x in fb.items():
        L.append(f"| {c} | {', '.join(f'{v:.1f}' for v in x['mean_accepted'])} | "
                 f"{', '.join(f'{100 * v:.0f}%' for v in x['share_band'])} | {', '.join(map(str, x['kept']))} |")
    L += ["", "## 5. Precision of the design (rounds 1-3 vs 6-8, seeds pooled)", "",
          "| Condition | Measure | Change | 95% interval (problems resampled) | Half-width | Smallest reliably "
          "detectable change (80% power) | 95% interval, rounds resampled (indicative) |", "|---|---|---|---|---|---|---|"]
    for x in pr:
        f = (lambda v: "-" if v is None else f"{100 * v:+.1f}")
        h = (lambda v: "-" if v is None else f"{100 * v:.1f}")
        L.append(f"| {x['condition']} | {x['measure']} | {f(x['change'])} | {f(x['ci'][0])} to {f(x['ci'][1])} | "
                 f"±{h(x['half_width'])} | {h(x['mdc_80'])} points | {f(x['cluster_ci'][0])} to {f(x['cluster_ci'][1])} "
                 f"({x['clusters'][0]} and {x['clusters'][1]} rounds) |")
    L += ["", "Values in percentage points. The pre-registered smallest meaningful change is 10 points; where the smallest "
          "detectable change is larger, an \"Inconclusive\" verdict cannot distinguish a 10-point change from none. The "
          "round-resampled interval treats each run's round as a cluster; with only six clusters per block it is "
          "indicative only.", "", "## 6. H5 diversity changes (98.75% intervals, more decimals)", ""]
    for c, x in h5.items():
        lo, hi = x["ci"]
        L.append(f"- {c}: {x['change']:+.4f} ({lo:+.4f} to {hi:+.4f})")
    return L


def main(argv=None, runs_dir: Path = ROOT / "runs", analysis_dir: Path = ROOT / "analysis",
         docs_dir: Path = ROOT / "docs"):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", nargs="+", default=MAIN_RUNS)
    ap.add_argument("--difficulty-file", default=None)
    ap.add_argument("--oracle2-dir", default=None)
    ap.add_argument("--n-boot", type=int, default=5000)
    args = ap.parse_args(argv)
    runs = [A.load_run(Path(runs_dir) / r) for r in args.runs]
    settings = A.AnalysisSettings(block_size=3, n_boot=args.n_boot, fix_answer_format=True,
                                  difficulty_file=args.difficulty_file, oracle2_dir=args.oracle2_dir)
    diff = A.load_difficulty(args.difficulty_file)
    if args.difficulty_file:
        diff.update(A.regrade_math_difficulty(args.difficulty_file, runs))
    o2 = A.load_oracle2(args.oracle2_dir)
    out_dir = Path(analysis_dir) / "paper"
    ma = multi_accept(runs, o2)
    ck = checker_keep(runs)
    cl = changed_labels(runs, out_dir / "changed_labels.csv")
    fb = feedback_response(runs)
    pr = precision(runs, settings, diff, o2)
    h5 = h5_decimals(runs, settings, diff)
    L = report(ma, ck, cl, fb, pr, h5)
    print("\n".join(L))
    (out_dir / "paper_analyses.json").write_text(json.dumps({"multi_accept": ma, "checker_keep": ck,
                                                             "changed_labels": cl, "feedback": fb,
                                                             "precision": pr, "h5": h5}, indent=1),
                                                 encoding="utf-8")
    Path(docs_dir).mkdir(parents=True, exist_ok=True)
    (Path(docs_dir) / "PAPER_ANALYSES.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"\nWrote {Path(docs_dir) / 'PAPER_ANALYSES.md'} and {out_dir / 'changed_labels.csv'}. Paste the report to Claude.")
    return {"multi_accept": ma, "checker_keep": ck, "changed_labels": cl, "feedback": fb, "precision": pr, "h5": h5}


if __name__ == "__main__":
    main()
