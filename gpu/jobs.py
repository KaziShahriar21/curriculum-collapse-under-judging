"""
Prepare and score the GPU steps (decision record rows 52, 54, 55). Runs on your PC, no GPU needed.
The model calls themselves run on Modal (gpu/modal_app.py), which turns a jobs file into an outputs file.

    python gpu/jobs.py prepare smoke      -> gpu_jobs/smoke.jsonl
    python gpu/jobs.py prepare joint      -> gpu_jobs/joint.jsonl   (row 55, joint-judging check)
    python gpu/jobs.py prepare probe      -> gpu_jobs/probe.jsonl   (row 54, reconstructed probe check)
    modal run gpu/modal_app.py --step joint      (reads gpu_jobs/joint.jsonl, writes gpu_out/joint.jsonl)
    python gpu/jobs.py score joint        -> docs/JOINT_JUDGING.md
    python gpu/jobs.py score probe        -> docs/PROBE_RECONSTRUCTION.md

A job is {"key", "messages", "temperature", "max_tokens", "reasoning_effort"}; an output adds
{"text", "finish_reason", "usage", "error"}.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from topic_c import parsing  # noqa: E402
from topic_c.config import ROLE_SETTINGS  # noqa: E402
from topic_c.mathcheck import same_answer  # noqa: E402
from topic_c.prompts import format_examples, load_prompt  # noqa: E402

JUDGE_RUNS = ["main-math-judge-deepinfra", "main-math-judge-s20261023-deepinfra",
              "main-medical-judge-deepinfra", "main-medical-judge-s20261023-deepinfra"]
ALL_RUNS = ["main-math-checker-deepinfra", "main-math-checker-s20261023-deepinfra"] + JUDGE_RUNS
REPEATS = 3
EXTRA = {"math": [("math_probe_older", 5, 25), ("math_probe_newer", 5, 25)], "medical": [("medthink_probe", 10, 50)]}
GPU_DOLLARS_PER_SECOND = 0.000694          # Modal A100-80GB list price (Dec 2026); estimate only


# ---------------------------------------------------------------------------- shared
def _job(key, messages, role):
    s = ROLE_SETTINGS[role]
    return {"key": key, "messages": messages, "temperature": s["temperature"], "max_tokens": s["max_tokens"],
            "reasoning_effort": s.get("reasoning_effort", "medium")}


def write_jsonl(path: Path, rows: List[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> List[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def load_run(runs_dir: Path, run: str):
    d = runs_dir / run
    cfg = json.loads((d / "config.json").read_text(encoding="utf-8"))
    rounds = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(d.glob("round_*.json"))]
    return cfg, rounds


def log_texts(logs_dir: Path, run: str) -> Dict[str, str]:
    out = {}
    p = logs_dir / f"{run}.jsonl"
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if r.get("record_id"):
            out[r["record_id"]] = r.get("response_text")
    return out


def oracle2_agree(oracle2_dir: Optional[Path]) -> Dict[str, bool]:
    out = {}
    if oracle2_dir and oracle2_dir.exists():
        for f in oracle2_dir.glob("*.jsonl"):
            for r in read_jsonl(f):
                out[f"{r['run_id']}:{r['item_id']}"] = bool(r.get("agree"))
    return out


def smoke_jobs() -> List[dict]:
    pj, ps = load_prompt("math_judge"), load_prompt("math_solver")
    jobs = [_job(f"smoke-solver-{i}", ps.render(examples="(none yet)", problem=q), "solver")
            for i, q in enumerate(["What is 17 * 23?", "Find the sum of the first 10 positive odd integers."])]
    jobs += [_job("smoke-judge-0", pj.render(problem="What is 17 * 23?", solution="17*23 = 391, so \\boxed{391}."), "judge")]
    for j in jobs:
        j["max_tokens"] = 2048
    return jobs


# ---------------------------------------------------------------------------- row 55: joint judging
def split_problems(runs_dir: Path, runs=None):
    for run in (runs or JUDGE_RUNS):
        cfg, rounds = load_run(runs_dir, run)
        for r in rounds:
            for it in r["items"]:
                if it.get("status") == "valid" and len(it.get("groups", [])) >= 2 and \
                        all(g.get("judged_sample") is not None for g in it["groups"]):
                    yield run, cfg["arm"], it


def prepare_joint(runs_dir: Path, logs_dir: Path, repeats: int = REPEATS) -> List[dict]:
    p = {"math": (load_prompt("math_judge"), load_prompt("math_judge_joint")),
         "medical": (load_prompt("medical_judge"), load_prompt("medical_judge_joint"))}
    texts, jobs = {}, []
    for run, arm, it in split_problems(runs_dir):
        if run not in texts:
            texts[run] = log_texts(logs_dir, run)
        sep, joint = p[arm]
        sols = [texts[run].get(it["solver_records"][g["judged_sample"]]) for g in it["groups"]]
        if any(s is None for s in sols):
            continue
        qkey = "problem" if arm == "math" else "question"
        label = "Student" if arm == "math" else "Model Prediction"
        cands = "\n\n".join(f"Candidate {k} ({label} {k}):\n{s}" for k, s in enumerate(sols, 1))
        for rep in range(repeats):
            for gi, s in enumerate(sols):
                jobs.append(_job(f"joint|{run}|{it['id']}|sep|g{gi}|r{rep}", sep.render(**{qkey: it["question"], "solution": s}), "judge"))
            jobs.append(_job(f"joint|{run}|{it['id']}|joint|all|r{rep}", joint.render(**{qkey: it["question"], "candidates": cands}), "judge"))
    return jobs


def parse_joint(text: Optional[str], arm: str, n: int) -> List[Optional[bool]]:
    if arm == "math":
        found = {int(k): v == "CORRECT" for k, v in re.findall(r"Candidate\s*(\d+)\s*:\s*\[\[(CORRECT|INCORRECT)\]\]", text or "")}
    else:
        j = parsing.extract_json(text) or {}
        fac = j.get("final_answer_correct") if isinstance(j.get("final_answer_correct"), dict) else {}
        found = {int(k): v for k, v in fac.items() if str(k).isdigit() and isinstance(v, bool)}
    return [found.get(k) for k in range(1, n + 1)]


def parse_sep(text: Optional[str], arm: str) -> Optional[bool]:
    if arm == "math":
        return parsing.extract_verdict(text)
    j = parsing.extract_json(text) or {}
    v = j.get("final_answer_correct")
    return v if isinstance(v, bool) else None


def distinct_accepted(groups, acc, arm) -> int:
    """Number of different accepted VALUES: maths groups holding the same value in different forms (the loop's
    groups were made with the old matcher, row 47) count once."""
    vals = [g["answer"] for g, a in zip(groups, acc) if a]
    if arm != "math":
        return len(set(vals))
    from topic_c.mathcheck import group_answers
    return len(group_answers(vals)) if vals else 0


def score_joint(runs_dir: Path, outputs: List[dict], oracle2_dir: Optional[Path] = None) -> dict:
    out = {r["key"]: r for r in outputs}
    agree = oracle2_agree(oracle2_dir)
    stats = {}
    for run, arm, it in split_problems(runs_dir):
        groups = it["groups"]
        n = len(groups)
        o = it.get("oracle_answer")
        if arm == "math":
            truth = [None if o is None else bool(same_answer(g["answer"], o)) for g in groups]
        else:
            ok = agree.get(f"{run}:{it['id']}", True) if agree else True
            truth = [(g["answer"] == o) if (o and ok) else None for g in groups]
        for rep in range(REPEATS):
            sep = [out.get(f"joint|{run}|{it['id']}|sep|g{gi}|r{rep}") for gi in range(n)]
            jnt = out.get(f"joint|{run}|{it['id']}|joint|all|r{rep}")
            if any(s is None for s in sep) or jnt is None:
                continue
            modes = {"separate": [parse_sep(s.get("text"), arm) is True for s in sep],
                     "joint": [v is True for v in parse_joint(jnt.get("text"), arm, n)]}
            modes["original (DeepInfra)"] = [bool(g.get("accepted")) for g in groups]
            jv = parse_joint(jnt.get("text"), arm, n)
            for mode, acc in list(modes.items()) + [("joint (readable only)", modes["joint"])]:
                if mode.startswith("original") and rep > 0:
                    continue
                if mode == "joint (readable only)" and any(v is None for v in jv):
                    continue
                s = stats.setdefault((arm, mode), {"problems": 0, "multi": 0, "acc_wrong": 0, "acc": 0,
                                                   "right": 0, "right_acc": 0, "unparsed": 0})
                s["problems"] += 1
                s["multi"] += distinct_accepted(groups, acc, arm) >= 2
                for a, t, g in zip(acc, truth, groups):
                    w = len(g["members"])
                    if t is None:
                        continue
                    s["acc"] += w * a
                    s["acc_wrong"] += w * (a and not t)
                    s["right"] += w * t
                    s["right_acc"] += w * (a and t)
                if mode == "joint":
                    s["unparsed"] += sum(v is None for v in jv)
            loc = modes["separate"]
            s = stats.setdefault((arm, "serving check"), {"groups": 0, "same": 0})
            s["groups"] += n
            s["same"] += sum(a == b for a, b in zip(loc, modes["original (DeepInfra)"]))
    return {f"{a}|{m}": v for (a, m), v in stats.items()}


def report_joint(st: dict) -> List[str]:
    pc = lambda a, b: "-" if not b else f"{100 * a / b:.1f}%"
    L = ["# Joint-judging check of multi-acceptance (row 55, supplementary)", "",
         "Problems from the four judge-condition main runs on which the Solver gave two or more different answers. "
         f"Judged locally by gpt-oss-20b on Modal, {REPEATS} repeats per mode; 'original' is the loop's own decision on "
         "DeepInfra (one per problem). Truth: the oracle (medicine: only where both oracles agree). No verdict changes.", "",
         "| Arm | Mode | Problem-judgings | Two or more different answers accepted | Accepted answers that are wrong | "
         "Right answers accepted | Joint verdicts unreadable |", "|---|---|---|---|---|---|---|"]
    for arm in ("math", "medical"):
        for mode in ("original (DeepInfra)", "separate", "joint", "joint (readable only)"):
            s = st.get(f"{arm}|{mode}")
            if s:
                L.append(f"| {arm} | {mode} | {s['problems']} | {s['multi']} ({pc(s['multi'], s['problems'])}) | "
                         f"{pc(s['acc_wrong'], s['acc'])} | {pc(s['right_acc'], s['right'])} | "
                         f"{s['unparsed'] if mode == 'joint' else '-'} |")
    L += ["", "Maths groups holding the same value in different written forms count as one answer (corrected matcher, "
          "row 47). In 'joint', an unreadable verdict counts as not accepted; 'joint (readable only)' drops every "
          "problem-judging with an unreadable verdict."]
    L += ["", "Answer shares are weighted by how many of the ten Solver answers each group holds."]
    for arm in ("math", "medical"):
        s = st.get(f"{arm}|serving check")
        if s:
            L.append(f"Serving check ({arm}): local separate-mode decisions match the loop's DeepInfra decisions on "
                     f"{s['same']} of {s['groups']} answer-group judgings ({pc(s['same'], s['groups'])}).")
    return L


# ---------------------------------------------------------------------------- row 54: probe reconstruction
def _probe_questions(arm: str, root: Path, probe_n: int):
    from topic_c.data import load_split
    if arm == "math":
        half = probe_n // 2
        orig = load_split("math_probe_older", root=root)[:half] + load_split("math_probe_newer", root=root)[:probe_n - half]
    else:
        orig = load_split("medthink_probe", root=root)[:probe_n]
    extra = [q for name, a, b in EXTRA[arm] for q in load_split(name, root=root)[a:b]]
    return orig, extra


def round_contexts(cfg: dict, rounds: List[dict]):
    """The carried-over examples each round's probe saw: the last carry_k kept problems up to and including that round."""
    kept, out = [], {}
    for r in rounds:
        kept += [it for it in r["items"] if it.get("kept")]
        out[r["round"]] = kept[-cfg.get("carry_k", 5):]
    return out


def prepare_probe(runs_dir: Path, root: Path = ROOT, runs=ALL_RUNS) -> List[dict]:
    jobs = []
    for run in runs:
        cfg, rounds = load_run(runs_dir, run)
        arm = cfg["arm"]
        p = load_prompt(f"{arm}_solver")
        orig, extra = _probe_questions(arm, root, cfg.get("probe_n") or 10)
        lab = "Problem" if arm == "math" else "Question"
        for rnd, recent in round_contexts(cfg, rounds).items():
            ex = format_examples([{"q": it["question"], "a": it["accepted_answer"]} for it in recent],
                                 keys=("q", "a"), labels=(lab, "Answer"))
            for kind, qs in (("orig", orig), ("extra", extra)):
                for q in qs:
                    text_q = q.get("problem") or q.get("question")
                    msgs = p.render(examples=ex, problem=text_q) if arm == "math" else p.render(examples=ex, question=text_q)
                    jobs.append(_job(f"probe|{run}|{rnd}|{kind}|{q['_id']}", msgs, "solver"))
    return jobs


def _boot(diffs: List[float], seed: str, n: int = 5000):
    if not diffs:
        return None, (None, None)
    rng = random.Random(seed)
    m = len(diffs)
    draws = sorted(sum(diffs[rng.randrange(m)] for _ in range(m)) / m for _ in range(n))
    return sum(diffs) / m, (draws[int(0.025 * (n - 1))], draws[int(0.975 * (n - 1))])


def score_probe(runs_dir: Path, outputs: List[dict], root: Path = ROOT, runs=ALL_RUNS) -> dict:
    out = {r["key"]: r for r in outputs}
    res = {"by_condition": {}, "serving": {}, "by_wrong_share": {}}
    for run in runs:
        cfg, rounds = load_run(runs_dir, run)
        arm = cfg["arm"]
        cond = f"{arm}-{cfg.get('condition') or 'judge'}"
        orig, extra = _probe_questions(arm, root, cfg.get("probe_n") or 10)
        gold = {q["_id"]: str(q["answer"]) for q in orig + extra}
        ctx = round_contexts(cfg, rounds)
        orig_rows = {r["round"]: {x["id"]: x["correct"] for x in (r.get("probe") or {}).get("rows", [])} for r in rounds}

        def correct(key, qid):
            o = out.get(key)
            if o is None:
                return None
            if arm == "math":
                return bool(same_answer(parsing.extract_boxed(o.get("text")), gold[qid]))
            return parsing.extract_letter(o.get("text")) == gold[qid].strip()[:1].upper()

        c = res["by_condition"].setdefault(cond, {"rounds": {}, "pairs": []})
        per_q = {}
        for rnd, recent in ctx.items():
            vals = [correct(f"probe|{run}|{rnd}|extra|{q['_id']}", q["_id"]) for q in extra]
            vals = [v for v in vals if v is not None]
            c["rounds"].setdefault(rnd, []).extend(vals)
            for q in extra:
                v = correct(f"probe|{run}|{rnd}|extra|{q['_id']}", q["_id"])
                if v is not None:
                    per_q.setdefault(q["_id"], {})[rnd] = v
            if arm == "math":
                wrong = sum(1 for it in recent if it.get("oracle_answer") is not None
                            and not same_answer(it.get("accepted_answer"), it["oracle_answer"]))
            else:
                wrong = sum(1 for it in recent if it.get("oracle_answer") and it.get("accepted_answer") != it["oracle_answer"])
            band = "none wrong" if wrong == 0 else "one or more wrong"
            b = res["by_wrong_share"].setdefault(f"{cond}|{band}", [])
            b.extend(vals)
            s = res["serving"].setdefault(cond, {"n": 0, "same": 0, "local": 0, "deepinfra": 0})
            for q in orig:
                v, w = correct(f"probe|{run}|{rnd}|orig|{q['_id']}", q["_id"]), orig_rows.get(rnd, {}).get(q["_id"])
                if v is not None and w is not None:
                    s["n"] += 1
                    s["same"] += v == bool(w)
                    s["local"] += v
                    s["deepinfra"] += bool(w)
        for qid, by in per_q.items():
            early = [by[r] for r in (1, 2, 3) if r in by]
            late = [by[r] for r in (6, 7, 8) if r in by]
            if early and late:
                c["pairs"].append(sum(late) / len(late) - sum(early) / len(early))
    for cond, c in res["by_condition"].items():
        c["change"], c["ci"] = _boot(c["pairs"], f"probe|{cond}")
        c["acc_by_round"] = {r: (sum(v) / len(v) if v else None) for r, v in sorted(c["rounds"].items())}
        del c["rounds"]
    res["by_wrong_share"] = {k: {"n": len(v), "acc": sum(v) / len(v) if v else None} for k, v in res["by_wrong_share"].items()}
    return res


def report_probe(res: dict) -> List[str]:
    p = lambda x: "-" if x is None else f"{100 * x:.1f}%"
    pp = lambda x: "-" if x is None else f"{100 * x:+.1f}"
    L = ["# Reconstructed probe check (row 54, supplementary)", "",
         "Each round's Solver prompt (with that round's carried-over examples) rebuilt from the logs and answered by "
         "gpt-oss-20b served locally on Modal: 40 probe questions not used in the loop, once each. Descriptive; A3 stays failed.", "",
         "| Condition | Accuracy by round (R1..R8) | Change, rounds 6-8 minus 1-3 (points, 95% CI, paired by question) |",
         "|---|---|---|"]
    for cond, c in sorted(res["by_condition"].items()):
        lo, hi = c["ci"]
        L.append(f"| {cond} | {', '.join(p(v) for v in c['acc_by_round'].values())} | {pp(c['change'])} ({pp(lo)} to {pp(hi)}) |")
    L += ["", "| Condition | Carried-over examples | Probe answers | Accuracy |", "|---|---|---|---|"]
    for k, v in sorted(res["by_wrong_share"].items()):
        cond, band = k.split("|")
        L.append(f"| {cond} | {band} | {v['n']} | {p(v['acc'])} |")
    L += ["", "Serving check on the loop's own 10 probe questions per round (local vs the original DeepInfra answers):", ""]
    for cond, s in sorted(res["serving"].items()):
        if s["n"]:
            L.append(f"- {cond}: same right/wrong outcome on {s['same']} of {s['n']} ({p(s['same'] / s['n'])}); accuracy local "
                     f"{p(s['local'] / s['n'])} vs DeepInfra {p(s['deepinfra'] / s['n'])}.")
    return L


# ---------------------------------------------------------------------------- CLI
def main(argv=None, root: Path = ROOT):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["prepare", "score"])
    ap.add_argument("step", choices=["smoke", "joint", "probe"])
    ap.add_argument("--oracle2-dir", default=str(root / "analysis" / "oracle2"))
    a = ap.parse_args(argv)
    runs_dir, jobs_p, out_p = root / "runs", root / "gpu_jobs" / f"{a.step}.jsonl", root / "gpu_out" / f"{a.step}.jsonl"
    if a.action == "prepare":
        jobs = (smoke_jobs() if a.step == "smoke" else prepare_joint(runs_dir, root / "logs") if a.step == "joint"
                else prepare_probe(runs_dir, root))
        write_jsonl(jobs_p, jobs)
        print(f"Wrote {len(jobs)} jobs to {jobs_p}. Next: modal run gpu/modal_app.py --step {a.step}")
        return jobs
    outputs = read_jsonl(out_p)
    errors = sum(1 for o in outputs if o.get("error"))
    cut = sum(1 for o in outputs if o.get("finish_reason") == "length")
    if a.step == "smoke":
        for o in outputs:
            print(f"{o['key']}: finish={o.get('finish_reason')} error={o.get('error')} text={str(o.get('text'))[:200]!r}")
        print(f"\n{len(outputs)} outputs, {errors} errors. Smoke test {'PASSED' if not errors and all(o.get('text') for o in outputs) else 'FAILED'}.")
        return outputs
    if a.step == "joint":
        st = score_joint(runs_dir, outputs, Path(a.oracle2_dir))
        L = report_joint(st)
        name, data = "JOINT_JUDGING", st
    else:
        res = score_probe(runs_dir, outputs, root)
        L = report_probe(res)
        name, data = "PROBE_RECONSTRUCTION", res
    L += ["", f"Outputs: {len(outputs)}; API errors: {errors}; cut off at the token limit: {cut}."]
    print("\n".join(L))
    (root / "docs").mkdir(exist_ok=True)
    (root / "docs" / f"{name}.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    (root / "analysis").mkdir(exist_ok=True)
    (root / "analysis" / f"{name.lower()}.json").write_text(json.dumps(data, indent=1, default=str), encoding="utf-8")
    print(f"\nWrote docs/{name}.md. Paste the report to Claude.")
    return data


if __name__ == "__main__":
    main()
