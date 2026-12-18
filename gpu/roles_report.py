"""Report for the model-selection analysis (row 57) from a downloaded run folder.

    python gpu/roles_report.py roles_results/<run_id>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gpu import roles_core as R  # noqa: E402


def load(run_dir: Path) -> dict:
    res = {}
    for d in sorted(p for p in run_dir.iterdir() if p.is_dir()):
        f = {t: d / f"{t}.jsonl" for t in ("judge", "solver", "challenger")}
        s = json.loads((d / "summary.json").read_text()) if (d / "summary.json").exists() else {}
        rows = {t: [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
                for t, p in f.items() if p.exists()}
        if "solver" in rows:
            tt = bool(R.CANDIDATES.get(d.name, {}).get("think_tags"))
            for r in rows["solver"]:
                r["correct_as_run"] = r.get("correct")
                r["correct"] = R.solver_correct(r.get("text"), r["gold"], r["domain"], tt)
        res[d.name] = {"summary": s, **rows}
    return res


def pct(x):
    return "-" if x is None or x != x else f"{100 * x:.1f}%"


def report(run_dir: Path) -> list:
    data = load(run_dir)
    L = [f"# Model-selection analysis {run_dir.name} (row 57, done after the study)", "",
         "## Screening against the study's criteria", "", "| Model | Screen | Why |", "|---|---|---|"]
    L += [f"| {m} | {r} | {why} |" for m, r, why in R.SCREENING]
    L += ["", "## Judge (study's judge prompts; replies with known right/wrong labels)", "",
          "| Model | Domain | n | Verdict accuracy, no verdict = wrong (95% CI) | Accuracy, loop convention | Accepts wrong replies | Rejects right replies | No verdict |",
          "|---|---|---|---|---|---|---|---|"]
    rule_in = {}
    for m, d in data.items():
        if "judge" not in d or "solver" not in d:
            L.append(f"| {m} | (judge or Solver test missing) | | | | | | |")
            continue
        for dom in ("math", "medical", "pooled"):
            rows = [r for r in d["judge"] if dom == "pooled" or r["domain"] == dom]
            s = R.judge_summary(rows)
            L.append(f"| {m} | {dom} | {s['n']} | {pct(s['accuracy'])} ({pct(s['ci'][0])}-{pct(s['ci'][1])}) | "
                     f"{pct(s['accuracy_study'])} | {pct(s['false_accept'])} | {pct(s['false_reject'])} | {pct(s['unreadable'])} |")
        js = R.judge_summary(d["judge"])
        solver_sorted = sorted(d["solver"], key=lambda r: r["id"])
        judge_sorted = sorted(d["judge"], key=lambda r: r["id"])
        ss = R.solver_summary(solver_sorted)
        t = d["summary"].get("tasks", {})
        n = t.get("judge", {}).get("n", 0) + t.get("solver", {}).get("n", 0)
        secs = t.get("judge", {}).get("seconds", 0) + t.get("solver", {}).get("seconds", 0)
        rule_in[m] = {"judge_acc": js["accuracy"], "solver_acc": ss["accuracy"],
                      "judge_right": [R.verdict_correct(r) for r in judge_sorted],
                      "solver_right": [r["correct"] is True for r in solver_sorted],
                      "gpu_s_per_100": 100 * secs / n if n else float("inf")}
    L += ["", "## Solver (study's Solver prompts, no carried-over examples)", "",
          "Scored with the current answer reader (thousands separators such as 262{,}500 removed before matching; "
          "added after the run). 'As run' is the score the run itself recorded.", "",
          "| Model | Set | n | Accuracy (95% CI) | As run | No answer |", "|---|---|---|---|---|---|"]
    for m, d in data.items():
        if "solver" not in d:
            continue
        for s_name in sorted({r["set"] for r in d["solver"]}) + ["pooled"]:
            rows = [r for r in d["solver"] if s_name == "pooled" or r["set"] == s_name]
            s = R.solver_summary(rows)
            as_run = sum(r.get("correct_as_run") is True for r in rows) / len(rows) if rows else float("nan")
            L.append(f"| {m} | {s_name} | {s['n']} | {pct(s['accuracy'])} ({pct(s['ci'][0])}-{pct(s['ci'][1])}) | "
                     f"{pct(as_run)} | {pct(s['no_answer'])} |")
    L += ["", "## Challenger (maths, descriptive) and cost", "",
          "| Model | Challenger calls | Usable | Program agrees with boxed answer | GPU seconds per 100 answers | "
          "Cut off at 16,384 tokens (judge/Solver) | Start-up minutes |", "|---|---|---|---|---|---|---|"]
    for m, d in data.items():
        c = d.get("challenger", [])
        t = d["summary"].get("tasks", {})
        cut = t.get("judge", {}).get("cut_off", 0) + t.get("solver", {}).get("cut_off", 0)
        L.append(f"| {m} | {len(c)} | {pct(sum(r['usable'] for r in c) / len(c)) if c else '-'} | "
                 f"{pct(sum(r['program_agrees'] for r in c) / len(c)) if c else '-'} | "
                 f"{rule_in.get(m, {}).get('gpu_s_per_100', float('nan')):.0f} | {cut} | "
                 f"{d['summary'].get('load_seconds', 0) / 60:.1f} |")
    L += ["", "## Decision rule (fixed in row 57 before running)", ""]
    if "gpt-oss-20b" in rule_in and len(rule_in) >= 2:
        r = R.apply_rule(rule_in)
        ci = lambda t: f"{100 * t[0]:+.1f} points (95% CI {100 * t[1]:+.1f} to {100 * t[2]:+.1f})"
        L += [f"- Best judge (pooled accuracy, 400 replies): {r['best_judge']}."]
        L += [f"  - {m}: best judge minus {m}: {ci(t)}" for m, t in r["judge_vs_best"].items() if m != r["best_judge"]]
        L += ["- Solver compared with gpt-oss-20b (the study's loop model), same 400 questions:"]
        L += [f"  - {m} minus gpt-oss-20b: {ci(t)}" for m, t in r["solver_vs_reference"].items() if m != "gpt-oss-20b"]
        L += [f"- Eligible for the loop role (not worse than the best judge, and not worse than gpt-oss-20b as Solver; "
              f"'worse' = 95% CI excludes 0 and gap of at least 5 points): {', '.join(r['eligible_loop']) or 'none'}.",
              f"- **Loop model chosen by the rule (least GPU time among those): {r['loop']}** (used in the study: gpt-oss-20b).",
              "- Clearly stronger than the loop model on the Solver test: "
              + (", ".join(f"{m} ({ci((dd, lo, hi))})" for m, dd, lo, hi in r["stronger_than_loop"]) or "none") + ".",
              f"- **Oracle chosen by the rule: {r['oracle']}** (used in the study: gpt-oss-120b).",
              "", "What this can and cannot show: it checks whether the study's choice was reasonable among four "
              "open-weight reasoning models on known-answer benchmark items, judged replies from a 1.5B model, one "
              "run per model. It does not show how the study's results would change with another model, and it "
              "does not re-test the second medical oracle."]
    else:
        L.append("- Not applied: gpt-oss-20b and at least one other model must have finished.")
    return L


def main():
    run_dir = Path(sys.argv[1])
    L = report(run_dir)
    print("\n".join(L))
    out = ROOT / "docs" / f"ROLES_{run_dir.name}.md"
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"\nWrote {out.relative_to(ROOT)}. Paste the report to Claude.")


if __name__ == "__main__":
    main()
