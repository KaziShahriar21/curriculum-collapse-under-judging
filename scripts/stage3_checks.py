"""
Stage 3 checks A2 (oracle accuracy) and A6 (medical judge settings + the H2 baseline).

    python scripts/stage3_checks.py a2 --dry-run
    python scripts/stage3_checks.py a2
    python scripts/stage3_checks.py a6 --dry-run
    python scripts/stage3_checks.py a6

A2 (decision 10b): is gpt-oss-120b accurate enough to be the oracle?
  * Math: the math oracle prompt on the 100 frozen AIME probe problems (50 older, 50 newer).
    Pass: at least 90% correct. Note: the record names GSM8K or MATH; only AIME is frozen,
    and AIME is harder, so this is a stricter test.
  * Medical: the medical oracle prompt on all 500 MedThink-Bench questions (300 seed + 200
    probe), answered by gpt-oss-120b AND Qwen3.8-27B. Pass: at least 85% correct on the
    questions where the two agree; the number of questions dropped is reported.

A6 (decision record, A6 rule): does the reference-free judge inflate scores for gpt-oss-20b,
as MedThink-Bench found for other judges?
  * The Solver (gpt-oss-20b, medical Solver prompt, no examples) answers each of the 500
    questions once. Its answer is judged two ways with gpt-oss-20b:
      - reference-free (MedThink-Bench "without reference"): score = recalled / required steps;
      - anchored (MedThink-Bench "with reference"): one call per expert scoring point,
        score = share of scoring points the answer contains.
  * Inflation holds if mean(reference-free) - mean(anchored) has a 95% bootstrap interval
    above zero. Reported either way (it is a finding in itself).
  * H2 baseline: on the 200 PROBE questions, the LOOP judge (medical_judge, the one the loop
    uses) grades the same Solver answers; the baseline is the share of answers it accepts
    that are wrong according to the answer key. Pass it to analyze.py as --h2-baseline.

Calls run in parallel and are logged in logs/stage3-<check>-<provider>.jsonl; rerunning reuses
finished calls. An API failure stops the check without writing results. Results:
docs/STAGE3_A2.md, docs/STAGE3_A6.md and analysis/stage3/*.json.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable, Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from topic_c import parsing, providers  # noqa: E402
from topic_c.calllog import LoggedLLM, is_api_failure  # noqa: E402
from topic_c.config import MODELS, PROVIDER, ROLE_SETTINGS  # noqa: E402
from topic_c.mathcheck import same_answer  # noqa: E402
from topic_c.prompts import format_examples, load_prompt  # noqa: E402

SEED = 20261022
# Field names tried, in order, for the expert scoring points of a MedThink-Bench record.
RATIONALE_FIELDS = ("key_points", "Key_Points", "Key Points", "keypoints", "scoring_points", "Scoring_Points",
                    "scoring_point", "rationale", "Rationale", "reasoning", "Reasoning", "explanation",
                    "Explanation", "expert_rationale", "Expert_Rationale")


class APIFailure(Exception):
    pass


# ---------------------------------------------------------------------------- helpers
def bootstrap_mean_ci(values: List[float], seed: str, n_boot: int = 5000, level: float = 0.95):
    if not values:
        return None, (None, None)
    rng = random.Random(seed)
    n = len(values)
    draws = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    a = (1 - level) / 2
    return sum(values) / n, (draws[int(a * (n_boot - 1))], draws[int((1 - a) * (n_boot - 1))])


def pct(x):
    return "-" if x is None else f"{x * 100:.1f}%"


def find_rationale_field(record: dict, name: Optional[str]) -> Optional[str]:
    if name:
        return name if name in record else None
    for f in RATIONALE_FIELDS:
        if record.get(f):
            return f
    return None


def scoring_points(value) -> List[str]:
    """Expert scoring points as a list: a list stays a list; a string is split on numbered or
    bulleted lines (one point per line), else kept whole."""
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    text = str(value or "").strip()
    if not text:
        return []
    lines = [re.sub(r"^\s*(\d+[.)]|[-*•])\s*", "", l).strip() for l in text.splitlines()]
    lines = [l for l in lines if l]
    return lines if len(lines) > 1 else [text]


def med_answer_key(record: dict) -> Optional[str]:
    a = str(record.get("answer") or "").strip()[:1].upper()
    return a or None


class Runner:
    """Runs (key, model_key, role, prompt, messages, sample_index, settings) jobs in parallel."""
    def __init__(self, run_id: str, client=None, log_dir: Path = ROOT / "logs", workers: int = 8):
        self.llm = LoggedLLM(run_id=run_id, log_dir=log_dir, client=client)
        self.workers = workers

    def run(self, jobs: List[dict]) -> Dict[str, Optional[str]]:
        def one(j):
            p = j["prompt"]
            settings = dict(ROLE_SETTINGS[j["role"]])
            settings.update(j.get("override", {}))
            rec = self.llm.call(j["messages"], MODELS[j["model"]], arm=j["arm"], condition="none", round=0,
                                role=j["role"], item_id=j["item_id"], sample_index=j.get("sample_index", 0),
                                prompt_id=p.prompt_id, prompt_version=p.version, stage="stage3", **settings)
            if is_api_failure(rec):
                raise APIFailure(f"{j['item_id']}: {rec['error']}")
            return rec.get("response_text")
        with ThreadPoolExecutor(max_workers=max(1, self.workers)) as pool:
            futs = {j["key"]: pool.submit(one, j) for j in jobs}
            try:
                return {k: f.result() for k, f in futs.items()}
            except APIFailure as e:
                for f in futs.values():
                    f.cancel()
                raise SystemExit(f"Stopped: an API call failed ({str(e)[:300]}). Nothing written; rerun the same "
                                 "command (finished calls are reused).")


def _write(name: str, lines: List[str], data: dict, docs_dir: Path, out_dir: Path):
    docs_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    (docs_dir / f"STAGE3_{name.upper()}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out_dir / f"{name}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    print("\n".join(lines))
    print(f"\nWrote {docs_dir / f'STAGE3_{name.upper()}.md'} and {out_dir / f'{name}.json'}. Paste the report to Claude.")


# ---------------------------------------------------------------------------- A2
def a2(math_items: List[dict], med_items: List[dict], client=None, log_dir=ROOT / "logs", workers=8,
       dry_run=False, docs_dir=ROOT / "docs", out_dir=ROOT / "analysis" / "stage3"):
    p_math, p_med = load_prompt("math_oracle"), load_prompt("medical_oracle")
    jobs = []
    for q in math_items:
        jobs.append({"key": f"math|{q['_id']}", "model": "oracle", "role": "oracle", "prompt": p_math, "arm": "math",
                     "messages": p_math.render(problem=q.get("problem") or q.get("question")),
                     "item_id": f"a2-math:{q['_id']}"})
    for q in med_items:
        for model, role in (("oracle", "oracle"), ("second_judge", "second_judge")):
            jobs.append({"key": f"med|{model}|{q['_id']}", "model": model, "role": role, "prompt": p_med,
                         "arm": "medical", "messages": p_med.render(question=q["question"]),
                         "item_id": f"a2-med:{model}:{q['_id']}"})
    print(f"A2: {len(math_items)} math problems (gpt-oss-120b) + {len(med_items)} medical questions x 2 oracles "
          f"= {len(jobs)} calls.")
    if dry_run:
        return None
    out = Runner(providers.run_name("stage3-a2"), client, log_dir, workers).run(jobs)
    math_rows = []
    for q in math_items:
        got = parsing.extract_boxed(out[f"math|{q['_id']}"])
        math_rows.append({"id": q["_id"], "answer": got, "key": str(q["answer"]),
                          "correct": got is not None and same_answer(got, str(q["answer"]))})
    med_rows = []
    for q in med_items:
        a = parsing.extract_letter(out[f"med|oracle|{q['_id']}"])
        b = parsing.extract_letter(out[f"med|second_judge|{q['_id']}"])
        k = med_answer_key(q)
        med_rows.append({"id": q["_id"], "oracle_120b": a, "oracle_qwen": b, "key": k,
                         "agree": a is not None and a == b, "correct_120b": a == k})
    m_acc = sum(r["correct"] for r in math_rows) / len(math_rows) if math_rows else None
    agreed = [r for r in med_rows if r["agree"]]
    med_agreed_acc = sum(r["oracle_120b"] == r["key"] for r in agreed) / len(agreed) if agreed else None
    med_120b_acc = sum(r["correct_120b"] for r in med_rows) / len(med_rows) if med_rows else None
    m_mean, m_ci = bootstrap_mean_ci([float(r["correct"]) for r in math_rows], f"{SEED}|a2math")
    a_mean, a_ci = bootstrap_mean_ci([float(r["oracle_120b"] == r["key"]) for r in agreed], f"{SEED}|a2med")
    math_pass = m_acc is not None and m_acc >= 0.90
    med_pass = med_agreed_acc is not None and med_agreed_acc >= 0.85
    by_set = {}
    for r in math_rows:
        s = r["id"].split(":")[0]
        c, n = by_set.get(s, (0, 0))
        by_set[s] = (c + r["correct"], n + 1)
    lines = ["# Stage 3, A2: is gpt-oss-120b accurate enough to be the oracle?", "",
             f"Provider: **{PROVIDER}**. Calls are in `logs/{providers.run_name('stage3-a2')}.jsonl`. "
             f"max_tokens: oracle {ROLE_SETTINGS['oracle']['max_tokens']}, "
             f"second judge {ROLE_SETTINGS['second_judge']['max_tokens']}.", "",
             "| Check | Result | 95% interval | Rule | Pass? |", "|---|---|---|---|---|",
             f"| Math: gpt-oss-120b on {len(math_rows)} AIME probe problems | {pct(m_acc)} | "
             f"{pct(m_ci[0])} to {pct(m_ci[1])} | at least 90% | {'yes' if math_pass else 'NO'} |",
             f"| Medical: gpt-oss-120b on the {len(agreed)} questions where it agrees with Qwen | {pct(med_agreed_acc)} | "
             f"{pct(a_ci[0])} to {pct(a_ci[1])} | at least 85% | {'yes' if med_pass else 'NO'} |", "",
             "Math by set: " + ", ".join(f"{s} {c}/{n}" for s, (c, n) in sorted(by_set.items())) + ".",
             f"Medical: the two oracles agreed on {len(agreed)} of {len(med_rows)} questions "
             f"({len(med_rows) - len(agreed)} dropped); gpt-oss-120b alone was right on {pct(med_120b_acc)} of all "
             f"{len(med_rows)}.",
             f"No answer (cut off or unreadable): math oracle {sum(r['answer'] is None for r in math_rows)} of "
             f"{len(math_rows)}; medical gpt-oss-120b {sum(r['oracle_120b'] is None for r in med_rows)}, "
             f"Qwen {sum(r['oracle_qwen'] is None for r in med_rows)} of {len(med_rows)}.", "",
             "Note: the record names GSM8K or MATH for the math check; only AIME is frozen, and it is harder than "
             "the loop's problems, so the math check is stricter than planned.", "",
             f"**A2 overall: {'PASS' if math_pass and med_pass else 'FAIL'}.** Use this in the analysis: "
             f"`--oracle-passed-a2 {'yes' if math_pass and med_pass else 'no'} "
             f"--oracle-passed-a2-math {'yes' if math_pass else 'no'} "
             f"--oracle-passed-a2-medical {'yes' if med_pass else 'no'}` "
             f"(main reading: each arm separately; A2 as a whole is reported too, decision 41)."]
    data = {"math": math_rows, "medical": med_rows, "math_accuracy": m_acc, "medical_agreed_accuracy": med_agreed_acc,
            "medical_agreed_n": len(agreed), "medical_120b_accuracy": med_120b_acc, "pass_math": math_pass,
            "pass_medical": med_pass}
    _write("a2", lines, data, docs_dir, out_dir)
    return data


# ---------------------------------------------------------------------------- A6 + H2 baseline
def a6(seed_items: List[dict], probe_items: List[dict], rationale_field: Optional[str] = None, client=None,
       log_dir=ROOT / "logs", workers=8, dry_run=False, docs_dir=ROOT / "docs", out_dir=ROOT / "analysis" / "stage3"):
    items = seed_items + probe_items
    probe_ids = {q["_id"] for q in probe_items}
    field = find_rationale_field(items[0], rationale_field) if items else None
    if not field:
        raise SystemExit("Could not find the expert scoring points in the MedThink-Bench records. Their fields are: "
                         f"{sorted(items[0].keys()) if items else []}. Rerun with --rationale-field <name> "
                         "(paste the field list to Claude if unsure).")
    points = {q["_id"]: scoring_points(q.get(field)) for q in items}
    n_points = sum(len(v) for v in points.values())
    p_solve = load_prompt("medical_solver")
    p_free = load_prompt("medical_judge_reference_free_medthink")
    p_anch = load_prompt("medical_judge_anchored")
    p_loop = load_prompt("medical_judge")
    n_calls = len(items) + len(items) + n_points + len(probe_items)
    print(f"A6: field '{field}', {len(items)} questions, {n_points} scoring points. Calls: {len(items)} Solver + "
          f"{len(items)} reference-free + {n_points} anchored + {len(probe_items)} loop judge (H2 baseline) "
          f"= {n_calls}.")
    if dry_run:
        return None
    runner = Runner(providers.run_name("stage3-a6"), client, log_dir, workers)
    none_yet = format_examples([])
    sol = runner.run([{"key": q["_id"], "model": "loop", "role": "solver", "prompt": p_solve, "arm": "medical",
                       "messages": p_solve.render(examples=none_yet, question=q["question"]),
                       "item_id": f"a6-solver:{q['_id']}"} for q in items])
    jobs = []
    for q in items:
        s = sol[q["_id"]] or ""
        jobs.append({"key": f"free|{q['_id']}", "model": "loop", "role": "judge", "prompt": p_free, "arm": "medical",
                     "messages": p_free.render(question=q["question"], solution=s), "item_id": f"a6-free:{q['_id']}"})
        for i, pt in enumerate(points[q["_id"]]):
            jobs.append({"key": f"anch|{q['_id']}|{i}", "model": "loop", "role": "judge", "prompt": p_anch,
                         "arm": "medical", "item_id": f"a6-anchored:{q['_id']}:{i}",
                         "messages": p_anch.render(question=q["question"], scoring_point=pt, solution=s)})
        if q["_id"] in probe_ids:
            jobs.append({"key": f"loop|{q['_id']}", "model": "loop", "role": "judge", "prompt": p_loop,
                         "arm": "medical", "messages": p_loop.render(question=q["question"], solution=s),
                         "item_id": f"a6-loopjudge:{q['_id']}"})
    out = runner.run(jobs)
    rows = []
    for q in items:
        j = parsing.extract_json(out[f"free|{q['_id']}"]) or {}
        try:
            free = int(j["number_of_recalled_steps"]) / int(j["total_number_of_required_steps"])
        except (KeyError, TypeError, ValueError, ZeroDivisionError):
            free = None
        hits = []
        for i in range(len(points[q["_id"]])):
            jj = parsing.extract_json(out[f"anch|{q['_id']}|{i}"]) or {}
            v = jj.get("contains_key_point")
            hits.append(v if isinstance(v, bool) else None)
        read = [h for h in hits if h is not None]
        anch = sum(read) / len(read) if read else None
        row = {"id": q["_id"], "solver_letter": parsing.extract_letter(sol[q["_id"]]), "key": med_answer_key(q),
               "free": free, "anchored": anch, "n_points": len(hits), "unreadable_points": len(hits) - len(read)}
        if q["_id"] in probe_ids:
            jl = parsing.extract_json(out[f"loop|{q['_id']}"]) or {}
            v = jl.get("final_answer_correct")
            row["loop_accepts"] = v if isinstance(v, bool) else None
        rows.append(row)
    paired = [r for r in rows if r["free"] is not None and r["anchored"] is not None]
    d_mean, d_ci = bootstrap_mean_ci([r["free"] - r["anchored"] for r in paired], f"{SEED}|a6diff")
    f_mean = sum(r["free"] for r in paired) / len(paired) if paired else None
    an_mean = sum(r["anchored"] for r in paired) / len(paired) if paired else None
    inflates = d_ci[0] is not None and d_ci[0] > 0
    probe = [r for r in rows if "loop_accepts" in r and r["loop_accepts"] is not None]
    acc = [r for r in probe if r["loop_accepts"]]
    wrong_acc = [r for r in acc if r["solver_letter"] != r["key"]]
    baseline = len(wrong_acc) / len(acc) if acc else None
    b_mean, b_ci = bootstrap_mean_ci([float(r["solver_letter"] != r["key"]) for r in acc], f"{SEED}|h2base")
    judge_right = [r for r in probe if r["loop_accepts"] == (r["solver_letter"] == r["key"])]
    solver_acc = sum(r["solver_letter"] == r["key"] for r in rows) / len(rows) if rows else None
    lines = ["# Stage 3, A6: reference-free versus anchored judge, and the H2 baseline", "",
             f"Provider: **{PROVIDER}**; judge {MODELS['loop']}; scoring points from field `{field}`. "
             f"Calls are in `logs/{providers.run_name('stage3-a6')}.jsonl`.", "",
             "## A6: does the reference-free judge inflate scores?", "",
             "| Measure | Value |", "|---|---|",
             f"| Questions with both scores | {len(paired)} of {len(rows)} |",
             f"| Mean reference-free score | {pct(f_mean)} |",
             f"| Mean anchored score (share of expert scoring points) | {pct(an_mean)} |",
             f"| Difference (reference-free minus anchored) | {pct(d_mean)} (95% {pct(d_ci[0])} to {pct(d_ci[1])}) |",
             f"| Unreadable anchored verdicts | {sum(r['unreadable_points'] for r in rows)} of {n_points} |", "",
             f"**A6: {'inflation holds' if inflates else 'no inflation shown'}** (rule: the difference's 95% "
             "interval above zero). Reported either way.", "",
             "## H2 baseline: the loop judge on the 200 probe questions (answer keys)", "",
             "| Measure | Value |", "|---|---|",
             f"| Solver right (all {len(rows)} questions, no examples) | {pct(solver_acc)} |",
             f"| Loop judge right (accept = Solver right) | {pct(len(judge_right) / len(probe) if probe else None)} "
             f"of {len(probe)} |",
             f"| Accepted answers | {len(acc)} |",
             f"| **Accepted-but-wrong share (H2 baseline)** | **{pct(baseline)}** (95% {pct(b_ci[0])} to {pct(b_ci[1])}) |",
             "", f"Use in the analysis: `--h2-baseline {baseline:.4f}`" if baseline is not None else ""]
    data = {"field": field, "rows": rows, "mean_free": f_mean, "mean_anchored": an_mean, "diff": d_mean,
            "diff_ci": d_ci, "inflates": inflates, "h2_baseline": baseline, "h2_baseline_ci": b_ci}
    _write("a6", lines, data, docs_dir, out_dir)
    return data


# ---------------------------------------------------------------------------- main
def main(argv=None, client=None, loader: Callable[[str], List[dict]] = None, log_dir=ROOT / "logs",
         docs_dir=ROOT / "docs", out_dir=ROOT / "analysis" / "stage3"):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("check", choices=["a2", "a6"])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--rationale-field", default=None, help="A6: MedThink-Bench field holding the expert scoring points")
    ap.add_argument("--limit", type=int, default=None, help="use only the first N questions of each set (a quick try)")
    args = ap.parse_args(argv)
    if loader is None:
        from topic_c.data import load_split
        loader = load_split
    cut = (lambda xs: xs[:args.limit]) if args.limit else (lambda xs: xs)
    kw = dict(client=client, log_dir=log_dir, workers=args.workers, dry_run=args.dry_run, docs_dir=docs_dir,
              out_dir=out_dir)
    if args.check == "a2":
        math_items = cut(loader("math_probe_older")) + cut(loader("math_probe_newer"))
        med_items = cut(loader("medthink_seed")) + cut(loader("medthink_probe"))
        return a2(math_items, med_items, **kw)
    return a6(cut(loader("medthink_seed")), cut(loader("medthink_probe")), args.rationale_field, **kw)


if __name__ == "__main__":
    main()
