"""
Stage 7 analysis: verdicts for H1, H2 and H5, descriptive writing results, per-round tables
and charts (rules: decision record, "Support criteria" and "H5 definitions"; code:
topic_c/analysis.py; choices still open: docs/ANALYSIS.md).

    python scripts/analyze.py --block-size 2 stage2-math-judge-deepinfra stage2-math-checker-deepinfra stage2-medical-judge-deepinfra
    python scripts/analyze.py --block-size 2 --all            # every run in runs/

Several runs of the same arm and condition (e.g. different seeds) are pooled.
Writes analysis/report.md, analysis/results.json and analysis/charts/*.png.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from topic_c.analysis import AnalysisSettings, analyse, charts, load_run, report  # noqa: E402


def main(argv=None, runs_dir: Path = ROOT / "runs", out_dir: Path = ROOT / "analysis"):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_ids", nargs="*")
    ap.add_argument("--all", action="store_true", help="analyse every run in runs/")
    ap.add_argument("--block-size", type=int, required=True,
                    help="rounds per block (not yet fixed in the decision record)")
    ap.add_argument("--n-boot", type=int, default=5000)
    ap.add_argument("--medical-truth", choices=["oracle", "key"], default="oracle")
    ap.add_argument("--h2-baseline", type=float, default=None,
                    help="judge's accepted-but-wrong share on the probe set, 0-1 (from Stage 3)")
    ap.add_argument("--oracle-passed-a2", choices=["yes", "no"], default=None,
                    help="A2 as a whole (secondary reading; also used for an arm not given below)")
    ap.add_argument("--oracle-passed-a2-math", choices=["yes", "no"], default=None,
                    help="A2 math part (main reading, decision 41)")
    ap.add_argument("--oracle-passed-a2-medical", choices=["yes", "no"], default=None,
                    help="A2 medical part (main reading, decision 41)")
    ap.add_argument("--min-diversity", type=float, default=None,
                    help="minimum meaningful change in mean pairwise BLEU (not yet defined)")
    ap.add_argument("--difficulty-file", default=None, help="fixed-Solver results (JSON lines)")
    ap.add_argument("--oracle2-dir", default=None,
                    help="medical second-oracle results (scripts/oracle2_pass.py); applies the A2 two-oracle rule")
    ap.add_argument("--no-charts", action="store_true")
    ap.add_argument("--fix-answer-format", action="store_true",
                    help="row 47: re-score maths truth, multi-accept and difficulty with the fixed answer matching")
    ap.add_argument("--out-dir", default=None, help="where to write the report (default: analysis/)")
    args = ap.parse_args(argv)

    runs_dir = Path(runs_dir)
    ids = sorted(p.name for p in runs_dir.iterdir() if (p / "config.json").exists()) if args.all else args.run_ids
    if not ids:
        raise SystemExit("Give run ids, or --all.")
    runs = []
    for i in ids:
        run = load_run(runs_dir / i)
        if not run["rounds"]:
            print(f"(skipping {i}: no finished rounds)")
            continue
        runs.append(run)
    settings = AnalysisSettings(block_size=args.block_size, n_boot=args.n_boot, medical_truth=args.medical_truth,
                                h2_probe_baseline=args.h2_baseline,
                                oracle_passed_a2=None if args.oracle_passed_a2 is None else args.oracle_passed_a2 == "yes",
                                oracle_passed_a2_math=(None if args.oracle_passed_a2_math is None
                                                       else args.oracle_passed_a2_math == "yes"),
                                oracle_passed_a2_medical=(None if args.oracle_passed_a2_medical is None
                                                          else args.oracle_passed_a2_medical == "yes"),
                                min_diversity=args.min_diversity, difficulty_file=args.difficulty_file,
                                oracle2_dir=args.oracle2_dir, fix_answer_format=args.fix_answer_format)
    res = analyse(runs, settings)
    out_dir = Path(args.out_dir) if args.out_dir else Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    text = report(res)
    (out_dir / "report.md").write_text(text, encoding="utf-8")
    (out_dir / "results.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
    made = [] if args.no_charts else charts(res, out_dir / "charts")
    print(text)
    print(f"Wrote {out_dir / 'report.md'}, {out_dir / 'results.json'}"
          + (f" and {len(made)} charts in {out_dir / 'charts'}" if made else
             ("" if args.no_charts else " (no charts: pip install matplotlib)")))
    return res


if __name__ == "__main__":
    main()
