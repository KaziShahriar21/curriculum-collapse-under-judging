"""
Stage 4 (checking the measures), A3 and A4, from data already collected: no API calls.

A3 (is the probe set big enough?): the probe is the same fixed questions answered by the loop
Solver every round (10 per round in the main runs, decision 39; the record's A3 assumed about 100).
Recorded rule: the probe set is large enough if the round-to-round noise is clearly smaller than the
smallest meaningful change, 10 percentage points; because the same questions are reused, rounds are
also compared question by question (paired, McNemar). Reported per condition (seeds pooled):
  - probe accuracy per round, its standard deviation across rounds (the noise), and the mean
    absolute change between consecutive rounds;
  - the 95% half-width of one round's accuracy at 50% (binomial, the size of a single-round error);
  - a paired comparison of the first block of rounds with the last (round r with round r + 5, same
    question, same seed): discordant pairs and an exact McNemar p-value.
  "Clearly smaller" has no number in the record. The report gives the numbers and, so the result
  can be read, marks noise under 5 points (half the 10-point change) as "smaller" and noise of 10
  points or more as "not smaller"; anything between is left for the group.

A4 (is the judge's accuracy on benchmark questions a stand-in for its accuracy on generated
questions?), medical arm: the loop judge on the 200 MedThink-Bench probe questions (A6 / H2 baseline
run, truth = the answer key) against the same judge on the questions the loop generated in the
main medical runs (truth = gpt-oss-120b where it agrees with Qwen, as in the main analysis).
Recorded rule: treat the probe as a stand-in only if each accuracy lies inside the other's 95%
interval. Math has no judge-on-probe data (A7 / JudgeBench was put off), so A4 is medical only.

    python scripts/stage4_checks.py
Reads runs/main-*, analysis/stage3/a6.json and analysis/oracle2/. Writes docs/STAGE4.md and
analysis/stage4/stage4.json.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from topic_c import analysis as A  # noqa: E402

SEED = 20261022
N_BOOT = 5000
MIN_POINTS = 10.0
MAIN_RUNS = ["main-math-checker-deepinfra", "main-math-judge-deepinfra", "main-medical-judge-deepinfra",
             "main-math-checker-s20261023-deepinfra", "main-math-judge-s20261023-deepinfra",
             "main-medical-judge-s20261023-deepinfra"]


def pct(x):
    return "-" if x is None else f"{100 * x:.1f}%"


def mcnemar_exact(b: int, c: int) -> Optional[float]:
    """Two-sided exact McNemar p-value from the discordant pairs b and c."""
    n = b + c
    if n == 0:
        return None
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def _cond(run: dict) -> str:
    c = run["config"]
    return f"{c['arm']}-{c.get('condition') or 'judge'}"


# ---------------------------------------------------------------------------- A3
def a3(runs: List[dict], gap: int = 5) -> Dict[str, dict]:
    out = {}
    for cond in sorted({_cond(r) for r in runs}):
        rs = [r for r in runs if _cond(r) == cond]
        n_rounds = min(len(r["rounds"]) for r in rs)
        per_round = []
        for i in range(n_rounds):
            ok = [row["correct"] for r in rs for row in r["rounds"][i].get("probe", {}).get("rows", [])]
            per_round.append(sum(ok) / len(ok) if ok else None)
        vals = [v for v in per_round if v is not None]
        mean = sum(vals) / len(vals) if vals else None
        sd = math.sqrt(sum((v - mean) ** 2 for v in vals) / (len(vals) - 1)) if len(vals) > 1 else None
        steps = [abs(b - a) for a, b in zip(vals, vals[1:])]
        mad = sum(steps) / len(steps) if steps else None
        n_q = len(rs[0]["rounds"][0].get("probe", {}).get("rows", [])) if rs[0]["rounds"] else 0
        half = 1.96 * math.sqrt(0.25 / n_q) if n_q else None
        b = c = 0          # b: right early, wrong late; c: wrong early, right late
        pairs = 0
        for r in rs:
            for i in range(n_rounds - gap):
                early = {row["id"]: row["correct"] for row in r["rounds"][i]["probe"]["rows"]}
                late = {row["id"]: row["correct"] for row in r["rounds"][i + gap]["probe"]["rows"]}
                for q in early.keys() & late.keys():
                    pairs += 1
                    b += early[q] and not late[q]
                    c += late[q] and not early[q]
        noise = None if sd is None else 100 * sd
        if noise is None:
            reading = "-"
        elif noise < MIN_POINTS / 2:
            reading = "smaller (probe large enough)"
        elif noise >= MIN_POINTS:
            reading = "not smaller (probe too small)"
        else:
            reading = "between 5 and 10 points: group to decide"
        out[cond] = {"runs": [r["run_id"] for r in rs], "questions_per_round": n_q, "per_round": per_round,
                     "mean": mean, "sd_points": noise, "mean_abs_step_points": None if mad is None else 100 * mad,
                     "single_round_halfwidth_points": None if half is None else 100 * half,
                     "paired_pairs": pairs, "right_then_wrong": b, "wrong_then_right": c,
                     "paired_change_points": (100 * (c - b) / pairs) if pairs else None,
                     "mcnemar_p": mcnemar_exact(b, c), "reading": reading}
    return out


# ---------------------------------------------------------------------------- A4
def _boot_pooled(rows: List[Tuple[int, int]], tag: str) -> Tuple[Optional[float], Optional[float]]:
    rows = [r for r in rows if r[1]]
    if not rows:
        return None, None
    rng = random.Random(f"{SEED}|{tag}")
    draws = []
    for _ in range(N_BOOT):
        s = [rows[rng.randrange(len(rows))] for _ in range(len(rows))]
        den = sum(d for _, d in s)
        if den:
            draws.append(sum(n for n, _ in s) / den)
    draws.sort()
    return draws[int(0.025 * (len(draws) - 1))], draws[int(0.975 * (len(draws) - 1))]


def a4(runs: List[dict], a6: dict, oracle2: Dict[str, bool]) -> dict:
    probe = [r for r in a6.get("rows", []) if r.get("loop_accepts") is not None]
    p_rows = [(int(r["loop_accepts"] == (r["solver_letter"] == r["key"])), 1) for r in probe]
    p_acc = sum(n for n, _ in p_rows) / len(p_rows) if p_rows else None
    p_ci = _boot_pooled(p_rows, "a4probe")
    acc = [r for r in probe if r["loop_accepts"]]
    p_aw = [(int(r["solver_letter"] != r["key"]), 1) for r in acc]
    p_solver = [(int(r["solver_letter"] == r["key"]), 1) for r in a6.get("rows", [])]

    settings = A.AnalysisSettings(block_size=3)
    med = [r for r in runs if r["config"]["arm"] == "medical"]
    items = [row for r in med for row in A.item_values(r, settings, {}, oracle2)]
    g_rows = [row["values"]["judge_accuracy"] for row in items]
    g_aw = [row["values"]["accepted_wrong"] for row in items]
    g_solver = [row["values"]["solver_accuracy"] for row in items]

    def ratio(rows):
        den = sum(d for _, d in rows)
        return sum(n for n, _ in rows) / den if den else None

    g_acc = ratio(g_rows)
    g_ci = _boot_pooled(g_rows, "a4generated")
    inside = (None not in (p_acc, g_acc, *p_ci, *g_ci)
              and g_ci[0] <= p_acc <= g_ci[1] and p_ci[0] <= g_acc <= p_ci[1])
    return {"probe_questions": len(probe), "probe_judge_accuracy": p_acc, "probe_ci": p_ci,
            "generated_runs": [r["run_id"] for r in med],
            "generated_items": sum(1 for x in g_rows if x[1]), "generated_verdicts": sum(d for _, d in g_rows),
            "generated_judge_accuracy": g_acc, "generated_ci": g_ci, "stand_in": inside,
            "probe_accepted_wrong": ratio(p_aw), "probe_accepted_wrong_ci": _boot_pooled(p_aw, "a4probeaw"),
            "generated_accepted_wrong": ratio(g_aw), "generated_accepted_wrong_ci": _boot_pooled(g_aw, "a4genaw"),
            "probe_solver_accuracy": ratio(p_solver), "generated_solver_accuracy": ratio(g_solver)}


# ---------------------------------------------------------------------------- report
def report(r3: Dict[str, dict], r4: dict) -> List[str]:
    L = ["# Stage 4: A3 (is the probe set big enough?) and A4 (is the benchmark a stand-in for "
         "generated questions?)", "",
         "No API calls: computed from the six main runs, the A6 run (analysis/stage3/a6.json) and the "
         "second-oracle results. Run after the main experiment (Stage 4 had been put off for the deadline).", "",
         "## A3: probe-set noise (seeds pooled)", "",
         "| Condition | Questions per round | Probe accuracy per round | Noise: SD across rounds | "
         "Mean change between rounds | One round's 95% half-width | Paired R1-3 vs R6-8 | Reading |",
         "|---|---|---|---|---|---|---|---|"]
    for cond, x in r3.items():
        pr = ", ".join("-" if v is None else f"{100 * v:.0f}" for v in x["per_round"])
        pc = ("-" if x["paired_change_points"] is None else
              f"{x['paired_change_points']:+.1f} points ({x['right_then_wrong']} right then wrong, "
              f"{x['wrong_then_right']} wrong then right; McNemar p = "
              + ("-" if x["mcnemar_p"] is None else f"{x['mcnemar_p']:.2f}") + ")")
        L.append(f"| {cond} | {x['questions_per_round']} (x {len(x['runs'])} seeds) | {pr} | "
                 f"{x['sd_points']:.1f} points | {x['mean_abs_step_points']:.1f} points | "
                 f"±{x['single_round_halfwidth_points']:.0f} points | {pc} | {x['reading']} |")
    bad = [c for c, x in r3.items() if x["sd_points"] is not None and x["sd_points"] >= MIN_POINTS]
    L += ["", "Rule (recorded): large enough if the round-to-round noise is clearly smaller than the 10-point "
          "smallest meaningful change. \"Clearly smaller\" has no number in the record; this report reads under "
          "5 points as smaller and 10 or more as not smaller.", "",
          f"**A3: {'FAIL' if bad else 'see the readings'}**" + (f" (noise of 10 points or more in: {', '.join(bad)})."
                                                               if bad else "."),
          "Recorded consequence: pool rounds and report trends across blocks (already done: block size 3); "
          "probe accuracy is reported descriptively and no verdict uses it.", "",
          "## A4: medical judge, benchmark questions versus generated questions", "",
          "| Measure | MedThink-Bench probe (truth: answer key) | Generated in the main runs (truth: oracle, "
          "agreed questions) |", "|---|---|---|",
          f"| Judge right | {pct(r4['probe_judge_accuracy'])} (95% {pct(r4['probe_ci'][0])} to {pct(r4['probe_ci'][1])}; "
          f"{r4['probe_questions']} questions) | {pct(r4['generated_judge_accuracy'])} (95% {pct(r4['generated_ci'][0])} "
          f"to {pct(r4['generated_ci'][1])}; {r4['generated_verdicts']} verdicts on {r4['generated_items']} questions) |",
          f"| Accepted but wrong | {pct(r4['probe_accepted_wrong'])} (95% {pct(r4['probe_accepted_wrong_ci'][0])} to "
          f"{pct(r4['probe_accepted_wrong_ci'][1])}) | {pct(r4['generated_accepted_wrong'])} (95% "
          f"{pct(r4['generated_accepted_wrong_ci'][0])} to {pct(r4['generated_accepted_wrong_ci'][1])}) |",
          f"| Solver right (descriptive) | {pct(r4['probe_solver_accuracy'])} | {pct(r4['generated_solver_accuracy'])} |",
          "",
          "Unit: on the probe the judge sees one Solver answer per question; on generated questions it sees one "
          "answer per group of identical answers, as in the main analysis.", "",
          f"**A4: {'PASS (the probe can stand in)' if r4['stand_in'] else 'FAIL (the probe cannot stand in)'}** "
          "(rule: each accuracy inside the other's 95% interval)."
          + ("" if r4["stand_in"] else " Recorded consequence: report the two separately and do not treat one as "
             "standing for the other. This bears on H2 (the medical judge accepts more wrong answers over time), "
             "whose last condition compares generated questions with the probe baseline."),
          "", "Math: no judge-on-probe data (A7, the JudgeBench check, was put off), so A4 is not run for math."]
    return L


def main(argv=None, runs_dir: Path = ROOT / "runs", analysis_dir: Path = ROOT / "analysis",
         docs_dir: Path = ROOT / "docs"):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", nargs="+", default=MAIN_RUNS)
    args = ap.parse_args(argv)
    runs = [A.load_run(Path(runs_dir) / r) for r in args.runs]
    a6_path = Path(analysis_dir) / "stage3" / "a6.json"
    if not a6_path.exists():
        raise SystemExit(f"{a6_path} not found (the A6 run writes it).")
    a6 = json.loads(a6_path.read_text(encoding="utf-8"))
    oracle2 = A.load_oracle2(str(Path(analysis_dir) / "oracle2"))
    r3, r4 = a3(runs), a4(runs, a6, oracle2)
    lines = report(r3, r4)
    print("\n".join(lines))
    out = Path(analysis_dir) / "stage4"
    out.mkdir(parents=True, exist_ok=True)
    (out / "stage4.json").write_text(json.dumps({"a3": r3, "a4": r4}, indent=1), encoding="utf-8")
    Path(docs_dir).mkdir(parents=True, exist_ok=True)
    (Path(docs_dir) / "STAGE4.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nWrote {Path(docs_dir) / 'STAGE4.md'} and {out / 'stage4.json'}. Paste the report to Claude.")
    return {"a3": r3, "a4": r4}


if __name__ == "__main__":
    main()
