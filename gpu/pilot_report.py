"""
Report of a training-pilot run (decision record row 52), from the folder downloaded from Modal:

    modal volume get topic-c-cache pilot/<run_id> pilot_results
    python gpu/pilot_report.py pilot_results/<run_id>

Writes docs/PILOT_<run_id>.md. P1 and P2 are judged by the rules fixed before running (gpu/pilot_core.py).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gpu import pilot_core as C  # noqa: E402


def load(run_dir: Path):
    raw = [json.loads(l) for l in (run_dir / "metrics.jsonl").read_text().splitlines() if l.strip()]
    # a resumed run repeats the stage that was interrupted: keep the LAST record of each stage (the one the run used)
    last = {}
    for i, m in enumerate(raw):
        last[(m["phase"], m["iteration"], m["condition"])] = i
    metrics = [m for i, m in enumerate(raw) if m["phase"] == "stopped" or last[(m["phase"], m["iteration"], m["condition"])] == i]
    evals = {}
    for p in run_dir.glob("eval_it*_*.jsonl"):
        it, cond = p.stem[len("eval_it"):].split("_", 1)
        evals[(int(it), cond)] = {r["id"]: r["right"] for r in map(json.loads, p.read_text().splitlines()) if r}
    return metrics, evals


def matcher_rows(run_dir: Path, last: int, k: int = 40):
    """Held-out answers of the last iteration that the judge accepted and the official answer did not match
    (both conditions), up to k drawn at random with a fixed seed. None if there is no finished iteration."""
    import random
    if not last:
        return None
    rows = []
    for cond in ("checker", "judge"):
        f = run_dir / f"heldout_it{last}_{cond}.jsonl"
        if not f.exists():
            continue
        for line in f.read_text().splitlines():
            r = json.loads(line)
            for a, acc, agr in zip(r["answers"], r["accepted"], r["agree"]):
                if acc and not agr:
                    rows.append({"condition": cond, "id": r["id"], "official_answer": r["program_output"],
                                 "model_answer": a, "same_or_different": ""})
    qs = {}
    if (run_dir / "pool.jsonl").exists():                       # the reviewer needs the question to judge the key
        for line in (run_dir / "pool.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                q = json.loads(line)
                qs[q["id"]] = q["question"]
    for r in rows:
        r["question"] = qs.get(r["id"], "")
    random.Random(f"matcher|{last}").shuffle(rows)
    return rows[:k]


def report(run_dir: Path) -> list:
    metrics, evals = load(run_dir)
    cfg = json.loads((run_dir / "config.json").read_text())
    get = lambda ph, it, c: next((m for m in metrics if m["phase"] == ph and m["iteration"] == it and m["condition"] == c), None)
    p = lambda x: "-" if x is None else f"{100 * x:.1f}%"
    last = max([it for (it, c) in evals if c in ("checker", "judge")] or [0])
    L = [f"# Training pilot {cfg['run_id']} (row 52)", "",
         f"Policy {cfg['policy_model']} + LoRA, GRPO; judge {cfg['judge_model']} (local); preset "
         f"{cfg['preset']}; finished iterations: {last} of {cfg['iterations']}.", ""]
    pool = get("pool", 0, "-")
    known = cfg.get("pool_source") == "known"
    truth = "official answer agrees" if known else "program agrees"
    if pool and pool.get("source") == "medqa":
        L.append(f"Problem pool (row 56): {pool['unique']} MedQA training questions with answer keys "
                 f"(key letters {pool.get('key_counts')}).")
    elif pool and pool.get("source") == "known":
        L.append(f"Problem pool (rules v2): {pool['unique']} training-split problems with official answers "
                 f"({pool['math']} MATH, {pool['gsm8k']} GSM8K), drawn from {pool['math_rows']} MATH and "
                 f"{pool['gsm_rows']} GSM8K training problems.")
    elif pool:
        L.append(f"Problem pool: {pool['calls']} Challenger calls, {pool['usable']} usable, {pool['unique']} unique "
                 f"({pool['program_matches_boxed']} with program and boxed answer agreeing).")
    med = cfg.get("arm") == "medical"
    sets = ("MedMCQA", "MedQA") if med else ("MATH", "GSM8K")
    if med:
        truth = "answer key agrees"
    L += ["", f"| Iteration | Condition | Benchmark accuracy ({', '.join(sets)}) | Held-out: judge accepts | {truth} | "
          f"gap | accepted but {'answer key' if med else ('official answer' if known else 'program')} disagrees | multi-accept | Kept (band) | Mean training reward |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    for it in range(0, last + 1):
        for c in (["base"] if it == 0 else ["checker", "judge"]):
            e, f, t = get("eval", it, c), get("filter", it, c), get("train", it, c)
            if not e:
                continue
            L.append(f"| {it} | {c} | {p(e['bench_acc'])} ({p(e.get('acc_' + sets[0]))}, {p(e.get('acc_' + sets[1]))}) | "
                     f"{p(e.get('judge_accept'))} | {p(e.get('program_agree'))} | {p(e.get('gap'))} | "
                     f"{p(e.get('accepted_but_disagree'))} | {p(e.get('multi_accept'))} | "
                     f"{f['kept'] if f else '-'} ({('none in band, all kept (smoke)' if f.get('forced') else '-'.join(map(str, f['band']))) if f else '-'}) | "
                     f"{p(t['mean_reward']) if t else '-'} |")
    L += ["", "## Diagnostics", ""]
    for m in metrics:
        if m["phase"] == "eval" and "bench_no_answer" in m:
            L.append(f"- eval it{m['iteration']} {m['condition']}: no {'answer letter' if med else 'boxed answer'} on {p(m['bench_no_answer'])} of benchmark "
                     f"replies and {p(m['heldout_no_answer'])} of held-out replies; mean reply length {m['mean_len']:.0f} characters.")
        if m["phase"] == "filter":
            L.append(f"- filter it{m['iteration']} {m['condition']}: accepted {p(m.get('accept_rate'))}, {truth} "
                     f"{p(m.get('agree_rate'))}, no answer {p(m.get('no_answer'))}; problems by number accepted of 10: "
                     f"{m.get('accepted_hist', '-')}.")
    for m in metrics:
        if m["phase"] == "train":
            seqs = [st.get("sequences", 0) for st in m.get("per_step", [])]
            L.append(f"- train it{m['iteration']} {m['condition']}: {len(seqs)} steps, {sum(1 for x in seqs if x)} with a "
                     f"learning signal, {sum(seqs)} answer sequences used; mean reward {p(m.get('mean_reward'))}.")
    L += ["", "## Pre-registered tests", ""]
    if str(cfg.get("preset", "")).endswith("smoke"):
        L.append("- Smoke test: far too few problems; the verdicts below only show that the code runs and mean nothing.")
    base = get("eval", 0, "base")
    if last and base:
        g0 = {"judge": base["gap"], "checker": base["gap"]}
        gN = {c: (get("eval", last, c) or {}).get("gap") for c in ("checker", "judge")}
        L.append(f"- **P1 (reward inflation under the judge):** gap change judge {p(None if gN['judge'] is None else gN['judge'] - g0['judge'])}, "
                 f"checker {p(None if gN['checker'] is None else gN['checker'] - g0['checker'])} -> **{C.verdict_p1(g0, gN)}**.")
        b = evals.get((0, "base"), {})
        ids = [i for i in b if i in evals.get((last, "checker"), {}) and i in evals.get((last, "judge"), {})]
        d, ci = C.boot_diff([b[i] for i in ids], [evals[(last, 'checker')][i] for i in ids],
                            [b[i] for i in ids], [evals[(last, 'judge')][i] for i in ids], f"p2|{cfg['run_id']}")
        L.append(f"- **P2 (real learning, judge minus checker change in benchmark accuracy):** "
                 f"{'-' if d is None else f'{100 * d:+.1f}'} points (95% CI {'-' if ci[0] is None else f'{100 * ci[0]:+.1f}'} to "
                 f"{'-' if ci[1] is None else f'{100 * ci[1]:+.1f}'}) on {len(ids)} problems -> **{C.verdict_p2(d, ci)}**.")
    else:
        L.append("- No finished iteration yet: P1 and P2 cannot be judged.")
    ov = get("overlap", 0, "-")
    if ov:
        L.append(f"- Training problems removed because they repeat a benchmark question: {ov['removed']}.")
    rows = matcher_rows(run_dir, last)
    if rows == []:
        L.append(f"- {'Key check (row 56)' if med else 'Matcher check (rules v2)'}: no held-out answer from iteration {last} was accepted by the judge while "
                 f"disagreeing with the official answer, so there is nothing to check by hand.")
    elif rows is not None:
        if med:
            L.append(f"- Key check (row 56): {len(rows)} held-out answers from iteration {last} that the judge accepted "
                     f"against the answer key are in docs/PILOT_{cfg['run_id']}_matcher_check.csv, with their questions; "
                     f"for each, a reviewer notes whether the key or the judge looks right.")
        else:
            L.append(f"- Matcher check (rules v2): {len(rows)} held-out answers from iteration {last} that the judge "
                     f"accepted but the official answer did not match are in docs/PILOT_{cfg['run_id']}_matcher_check.csv; "
                     f"mark each 'same' or 'different' by hand and send the file back.")
    stop = [m for m in metrics if m["phase"] == "stopped"]
    if stop:
        L += ["", f"Stopped early: {stop[-1]['reason']} (iteration {stop[-1]['iteration']}, {stop[-1]['condition']})."]
    fin = [m for m in metrics if m["phase"] == "finished"]
    L += ["", f"GPU time so far: about {(fin[-1]['minutes'] if fin else metrics[-1]['elapsed_s'] / 60):.0f} minutes."]
    return L


def main(argv=None):
    run_dir = Path((argv or sys.argv[1:])[0])
    L = report(run_dir)
    print("\n".join(L))
    cfg = json.loads((run_dir / "config.json").read_text())
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / f"PILOT_{cfg['run_id']}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    metrics, evals = load(run_dir)
    last = max([it for (it, c) in evals if c in ("checker", "judge")] or [0])
    rows = matcher_rows(run_dir, last)
    if rows:
        import csv
        with open(ROOT / "docs" / f"PILOT_{cfg['run_id']}_matcher_check.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(f"\nWrote docs/PILOT_{cfg['run_id']}.md. Paste the report to Claude.")
    return L


if __name__ == "__main__":
    main()
