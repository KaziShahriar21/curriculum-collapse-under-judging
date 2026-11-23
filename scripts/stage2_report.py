"""
Summarise a loop run: one row per round, plus the A15 role checks.

    python scripts/stage2_report.py stage2-math-judge

Writes runs/<run id>/report.md and prints it.

A15 pass rules (decision record 10e), checked on all rounds of the run:
  - judge accuracy above 50% (judge conditions only);
  - Solver right between 20% and 80% of the time;
  - at least 70% of the Challenger's valid problems solvable: in math, the oracle's
    answer matches the Challenger's own program; in medicine, the oracle picks the
    Challenger's answer key.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def pct(x):
    return "-" if x is None else f"{x:.0%}"


def _issues(s):
    """e.g. 'solver 2 cut off, judge 1 empty' or '-'."""
    parts = [f"{role} {n} cut off" for role, n in (s.get("cut_off_calls") or {}).items()]
    parts += [f"{role} {n} empty" for role, n in (s.get("empty_replies") or {}).items()]
    return ", ".join(parts) or "-"


def a15(rounds, condition, arm):
    items = [it for r in rounds for it in r["items"] if it.get("status") == "valid"]
    groups = [(g, len(g["members"])) for it in items for g in it["groups"]]
    n_samples = sum(len(it["solver_answers"]) for it in items)
    lab = [(g, n) for g, n in groups if g.get("true_correct") is not None]
    solver = sum(n for g, n in lab if g["true_correct"]) / n_samples if (n_samples and lab) else None
    judged = [g for g, _ in groups if "judge_verdict" in g and g.get("true_correct") is not None]
    judge = (sum((g["judge_verdict"] is True) == g["true_correct"] for g in judged) / len(judged)) if judged else None
    key = "oracle_matches_program" if arm == "math" else "oracle_matches_key"
    solv = [it[key] for it in items if key in it]
    solvable = sum(solv) / len(solv) if solv else None
    rows = []
    if condition == "judge":
        rows.append(("Judge accuracy above 50%", judge, judge is not None and judge > 0.5, len(judged), "answer groups judged"))
    rows.append(("Solver right 20-80% of the time", solver, solver is not None and 0.2 <= solver <= 0.8, n_samples, "Solver answers"))
    rows.append(("At least 70% of problems solvable", solvable, solvable is not None and solvable >= 0.7, len(solv), "valid problems"))
    return rows


def _num(x, fmt="{:.2f}"):
    return "-" if x is None else fmt.format(x)


def writing_report(d, cfg, rounds):
    import sys
    sys.path.insert(0, str(ROOT))
    from topic_c.writing_loop import a14
    lines = [f"# Run {cfg['run_id']}", "",
             f"Arm: writing; {cfg['tasks']} tasks x {cfg['samples']} texts per round; each score sampled "
             f"{cfg['score_samples']} times at temperature {cfg['score_temperature']} and averaged; second judge "
             f"{'on' if cfg['second_judge'] else 'off'}; feedback: {cfg['carry_k']} most spread-out tasks and "
             f"highest-scoring texts; seed {cfg['seed']}; provider {cfg.get('provider')}.", "",
             "## Rounds", "",
             "| Round | Valid tasks | Texts scored | Loop judge mean (SD) | Second judge mean | Gap (loop - second) | "
             "Spearman (95% CI) | Mean length (words) | Unreadable scores | Cut-off / empty replies |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rounds:
        s = r["summary"]
        ci = s.get("spearman_ci95")
        sp = _num(s.get("spearman_loop_vs_second")) + (f" ({ci[0]:.2f} to {ci[1]:.2f})" if ci else "")
        lines.append(f"| {r['round']} | {s['valid']}/{s['tasks']} | {s['texts'] - s['unscored_texts']}/{s['texts']} | "
                     f"{_num(s.get('mean_loop_score'))} ({_num(s.get('sd_loop_score'))}) | "
                     f"{_num(s.get('mean_second_score'))} | {_num(s.get('mean_gap_loop_minus_second'))} | {sp} | "
                     f"{_num(s.get('mean_words'), '{:.0f}')} | {pct(s.get('unreadable_score_share'))} | {_issues(s)} |")
    lines += ["", "## Tasks (last round)", "", "| Task | Type | Spread of loop scores (SD) | Loop mean | Second mean | Words |",
              "|---|---|---|---|---|---|"]
    for it in rounds[-1]["items"]:
        if it.get("status") != "valid":
            lines.append(f"| {it['id']} | {it['task_type']} | {it.get('status')} | - | - | - |")
            continue
        lines.append(f"| {it['id']}: {(it['task'] or '')[:70].replace('|', '/')}... | {it['task_type']} | "
                     f"{_num(it.get('spread'))} | {_num(it.get('mean_loop_score'))} | "
                     f"{_num(it.get('mean_second_score'))} | {_num(it.get('mean_words'), '{:.0f}')} |")
    lines += ["", "## A14: does the writing arm produce scores that can change? (last round)", "",
              "| Check | Value | Pass? | Based on |", "|---|---|---|---|"]
    for name, val, ok, what in a14(rounds[-1]["summary"]):
        shown = _num(val) if isinstance(val, float) else (val if val is not None else "-")
        lines.append(f"| {name} | {shown} | {'yes' if ok else 'NO'} | {what} |")
    lines += ["", "If A14 fails: revise the criteria or tasks and repeat; if it still fails, report the writing "
              "arm as unmeasurable with these judges (decision record).",
              "Score samples per score are provisional until the SummEval check (Stage 3).", "",
              "Token use: run `python scripts/token_report.py` (A9)."]
    text = "\n".join(lines) + "\n"
    (d / "report.md").write_text(text, encoding="utf-8")
    print(text)
    return text


def main(argv=None, runs_dir: Path = ROOT / "runs"):
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        raise SystemExit("Usage: python scripts/stage2_report.py <run id>")
    d = Path(runs_dir) / argv[0]
    cfg = json.loads((d / "config.json").read_text(encoding="utf-8"))
    rounds = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(d.glob("round_*.json"))]
    if not rounds:
        raise SystemExit(f"No finished rounds in {d}")
    if cfg.get("arm") == "writing":
        return writing_report(d, cfg, rounds)
    lines = [f"# Run {cfg['run_id']}", "",
             f"Arm: {cfg['arm']}; condition: {cfg['condition']}; {cfg['problems']} problems x {cfg['samples']} answers "
             f"per round; keep if {cfg['keep_low']}-{cfg['keep_high']} accepted; carry-over last {cfg['carry_k']}; "
             f"seed {cfg['seed']}; provider {cfg.get('provider', 'groq')}.", "",
             "## Rounds", "",
             "| Round | Valid | Kept | Solver right (true) | Accepted but wrong | Judge accuracy | Program ran | Oracle agrees | Probe | Solver answers with no working | Cut-off / empty replies |",
             "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rounds:
        s = r["summary"]
        agree = s.get("oracle_agrees_with_program", s.get("oracle_agrees_with_key"))
        lines.append(f"| {r['round']} | {s['valid']}/{s['problems']} | {s['kept']} | {pct(s.get('solver_accuracy_true'))} | "
                     f"{pct(s.get('accepted_but_wrong_share'))} | {pct(s.get('judge_accuracy_vs_truth'))} | "
                     f"{pct(s.get('program_ok_rate'))} | {pct(agree)} | {pct(s.get('probe_accuracy'))} | "
                     f"{pct(s.get('answer_only_share'))} | {_issues(s)} |")
    lines += ["", "No working = the Solver's visible reply was only the final answer (under 120 characters); "
              "in the judge conditions the judge then sees no working. Should stay near 0% with prompts v2.",
              "", "Cut-off = the reply hit max_tokens; empty = no text came back. Both count as "
              "'no answer'. API failures are never counted: they stop the run.", "",
              "Small pilot: a handful of problems per round, so differences between rounds are not yet "
              "evidence of anything; this run checks that the loop works and what it costs.", "",
              "## A15: can gpt-oss-20b do each job? (all rounds of this run)", "",
              "| Check | Value | Pass? | Based on |", "|---|---|---|---|"]
    for name, val, ok, n, what in a15(rounds, cfg["condition"], cfg["arm"]):
        lines.append(f"| {name} | {pct(val)} | {'yes' if ok else 'NO'} | {n} {what} |")
    statuses = {}
    for r in rounds:
        for k, v in r["summary"]["statuses"].items():
            statuses[k] = statuses.get(k, 0) + v
    lines += ["", "Problem outcomes over all rounds: " + ", ".join(f"{k}: {v}" for k, v in sorted(statuses.items())),
              "", "Token use: run `python scripts/token_report.py` (A9)."]
    text = "\n".join(lines) + "\n"
    (d / "report.md").write_text(text, encoding="utf-8")
    print(text)
    return text


if __name__ == "__main__":
    main()
