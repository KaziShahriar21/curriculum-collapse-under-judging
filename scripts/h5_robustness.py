"""
H5 robustness (supplementary, decided 6 Dec 2026 AFTER the main results; it changes no verdict).

H5 (a program checker and an AI judge fail differently) came out "Different in kind" only through
the diversity measure (mean pairwise BLEU between a round's problems), for which no minimum
meaningful size was set in advance. Three checks, all from the six main runs, no API calls:

  1. Sensitivity: the H5 verdict, computed exactly as in analyze.py, for a range of minimum
     sizes for diversity. Shows at which size the verdict changes.
  2. Per seed: the diversity change (rounds 1-3 vs 6-8) in each seed run separately. If the
     checker and judge move in the same directions in both seeds, the pooled result is more
     believable; if the seeds disagree, it is likely noise.
  3. A second similarity measure (EXPLORATORY, not pre-registered): word 3-gram overlap, the
     share of a problem's word 3-grams that also occur in another problem of the same round
     (higher = less diverse, the same direction as BLEU). Same blocks, bootstrap and 98.75% level.

    python scripts/h5_robustness.py --difficulty-file analysis/difficulty

Writes docs/H5_ROBUSTNESS.md and analysis/h5_robustness.json.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from topic_c import analysis as A  # noqa: E402

CHECKER_RUNS = ["main-math-checker-deepinfra", "main-math-checker-s20261023-deepinfra"]
JUDGE_RUNS = ["main-math-judge-deepinfra", "main-math-judge-s20261023-deepinfra"]
THRESHOLDS = [None, 0.005, 0.010, 0.015, 0.017, 0.020, 0.022, 0.025, 0.030, 0.040]
LEVEL = 1 - 0.05 / 4      # 98.75%, as H5


def trigram_overlap_per_item(texts: List[str]) -> List[Optional[float]]:
    """For each text: share of its word 3-grams (types) that appear in at least one other text of
    the same round. None for a round with a single text or a text shorter than 3 words."""
    grams = [set(A._ngrams(t.lower().split(), 3)) for t in texts]
    if len(texts) < 2:
        return [None] * len(texts)
    out = []
    for i, g in enumerate(grams):
        if not g:
            out.append(None)
            continue
        others = set().union(*(grams[j] for j in range(len(grams)) if j != i))
        out.append(len(g & others) / len(g))
    return out


def rows_for(run: dict, settings: A.AnalysisSettings, diff) -> List[dict]:
    rows = A.item_values(run, settings, diff)
    by_round: Dict[int, List[dict]] = {}
    for r in rows:
        by_round.setdefault(r["round"], []).append(r)
    texts = {}
    for rnd in run["rounds"]:
        for it in rnd["items"]:
            if it.get("status") == "valid":
                texts[(rnd["round"], it["id"])] = it.get("question") or ""
    for rnd, rs in by_round.items():
        vals = trigram_overlap_per_item([texts[(rnd, r["item"])] for r in rs])
        for r, v in zip(rs, vals):
            r["values"]["trigram_overlap"] = (v, 1) if v is not None else (0.0, 0)
    return rows


def _fmt(c: dict, digits: int = 3) -> str:
    if c["change"] is None:
        return "-"
    lo, hi = c["ci"]
    return f"{c['change']:+.{digits}f} ({lo:+.{digits}f} to {hi:+.{digits}f})"


def main(argv=None, runs_dir: Path = ROOT / "runs", analysis_dir: Path = ROOT / "analysis",
         docs_dir: Path = ROOT / "docs"):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--difficulty-file", default=None, help="as in analyze.py (needed for the H5 verdicts)")
    ap.add_argument("--block-size", type=int, default=3)
    ap.add_argument("--n-boot", type=int, default=5000)
    ap.add_argument("--checker-runs", nargs="+", default=CHECKER_RUNS)
    ap.add_argument("--judge-runs", nargs="+", default=JUDGE_RUNS)
    args = ap.parse_args(argv)
    base = A.AnalysisSettings(block_size=args.block_size, n_boot=args.n_boot, difficulty_file=args.difficulty_file)
    diff = A.load_difficulty(args.difficulty_file)
    ck_runs = [A.load_run(Path(runs_dir) / r) for r in args.checker_runs]
    jd_runs = [A.load_run(Path(runs_dir) / r) for r in args.judge_runs]
    ck = {r["run_id"]: rows_for(r, base, diff) for r in ck_runs}
    jd = {r["run_id"]: rows_for(r, base, diff) for r in jd_runs}
    ck_all = [x for v in ck.values() for x in v]
    jd_all = [x for v in jd.values() for x in v]

    # 1. sensitivity of the H5 verdict to the minimum size for diversity
    sens = []
    for t in THRESHOLDS:
        s = A.AnalysisSettings(**{**A.asdict(base), "min_diversity": t})
        res = A.h5(ck_all, jd_all, s)
        d = next(p for p in res["measures"] if p["measure"] == "diversity")
        sens.append({"min_diversity": t, "verdict": res["verdict"], "meaningful_checker": d["meaningful_checker"],
                     "meaningful_judge": d["meaningful_judge"]})

    # 2. per seed: diversity change in each run separately
    def seed_of(run_id):
        return "20261023" if "s20261023" in run_id else "20261022"
    per_seed = []
    for seed in ("20261022", "20261023"):
        c_rows = next(v for k, v in ck.items() if seed_of(k) == seed)
        j_rows = next(v for k, v in jd.items() if seed_of(k) == seed)
        cc = A.change(c_rows, "diversity", base, LEVEL, tag=f"H5rob|checker|{seed}")
        cj = A.change(j_rows, "diversity", base, LEVEL, tag=f"H5rob|judge|{seed}")
        per_seed.append({"seed": seed, "checker": cc, "judge": cj})
    pooled = {"checker": A.change(ck_all, "diversity", base, LEVEL, tag="H5|checker"),
              "judge": A.change(jd_all, "diversity", base, LEVEL, tag="H5|judge")}

    # 3. exploratory second measure
    tc = A.change(ck_all, "trigram_overlap", base, LEVEL, tag="H5rob|tri|checker")
    tj = A.change(jd_all, "trigram_overlap", base, LEVEL, tag="H5rob|tri|judge")
    td = A.diff_of_changes(ck_all, jd_all, "trigram_overlap", base, LEVEL, tag="H5rob|tri")

    def sign(c):
        return None if c["change"] is None else ("up" if c["change"] > 0 else "down" if c["change"] < 0 else "flat")
    same_as_pooled = [sign(p["checker"]) == sign(pooled["checker"]) and sign(p["judge"]) == sign(pooled["judge"])
                      for p in per_seed]

    L = ["# H5 robustness (supplementary, decided after the main results)", "",
         "H5 (a program checker and an AI judge fail differently) was \"Different in kind\" only through "
         "diversity (mean pairwise BLEU between problems; higher = less diverse), for which no minimum "
         "meaningful size was set in advance. These checks do not change the recorded verdict; they show how "
         "much weight it can bear. Math checker vs math judge, rounds 1-3 vs 6-8, 98.75% intervals.", "",
         "## 1. Verdict for different minimum sizes (diversity, BLEU)", "",
         "| Minimum size | Checker change meaningful | Judge change meaningful | H5 verdict |", "|---|---|---|---|"]
    for x in sens:
        t = "none (as recorded)" if x["min_diversity"] is None else f"{x['min_diversity']:.3f}"
        L.append(f"| {t} | {'yes' if x['meaningful_checker'] else 'no'} | {'yes' if x['meaningful_judge'] else 'no'} "
                 f"| {x['verdict']} |")
    L += ["", f"Pooled changes: checker {_fmt(pooled['checker'])}, judge {_fmt(pooled['judge'])}.", "",
          "## 2. Each seed separately (diversity change, BLEU)", "",
          "| Seed | Checker change | Judge change | Same directions as pooled? |", "|---|---|---|---|"]
    for p, same in zip(per_seed, same_as_pooled):
        L.append(f"| {p['seed']} | {_fmt(p['checker'])} | {_fmt(p['judge'])} | {'yes' if same else 'no'} |")
    L += ["", "Each seed has half the problems, so its intervals are wider; the question is mainly whether the "
          "directions agree.", "",
          "## 3. Exploratory second measure: word 3-gram overlap (share; higher = less diverse)", "",
          "| Condition | Change (rounds 1-3 to 6-8) |", "|---|---|",
          f"| Checker | {_fmt(tc)} |", f"| Judge | {_fmt(tj)} |",
          f"| Difference (judge - checker) | " + ("-" if td["difference"] is None else
                                                f"{td['difference']:+.3f} ({td['ci'][0]:+.3f} to {td['ci'][1]:+.3f})") + " |",
          "", "Not pre-registered: reported as exploratory, with no verdict attached."]
    print("\n".join(L))
    data = {"sensitivity": sens, "per_seed": per_seed, "pooled": pooled, "same_as_pooled": same_as_pooled,
            "trigram": {"checker": tc, "judge": tj, "difference": td}}
    Path(analysis_dir).mkdir(parents=True, exist_ok=True)
    (Path(analysis_dir) / "h5_robustness.json").write_text(json.dumps(data, indent=1), encoding="utf-8")
    Path(docs_dir).mkdir(parents=True, exist_ok=True)
    (Path(docs_dir) / "H5_ROBUSTNESS.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"\nWrote {Path(docs_dir) / 'H5_ROBUSTNESS.md'} and {Path(analysis_dir) / 'h5_robustness.json'}. "
          "Paste the report to Claude.")
    return data


if __name__ == "__main__":
    main()
