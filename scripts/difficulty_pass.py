"""
Difficulty with a FIXED Solver (decision record: difficulty = a fixed Solver's accuracy on each
round's problems, as in R-Zero Table 5). Run it on a finished loop run, any time afterwards.

The fixed Solver is the loop model (gpt-oss-20b) with the Solver prompt and NO past examples
("(none yet)"), the same settings as the loop's Solver, `--n` answers per problem (default 4).
Answers are graded against the oracle's answer for that problem (math: equivalent answers;
medical: the same letter; medical rows also store the grade against the Challenger's key).
Problems without an oracle answer are skipped.

    python scripts/difficulty_pass.py stage2-math-judge-deepinfra --dry-run
    python scripts/difficulty_pass.py stage2-math-judge-deepinfra stage2-math-checker-deepinfra stage2-medical-judge-deepinfra

Writes analysis/difficulty/<run id>.jsonl (one line per problem), which analyze.py reads with
    python scripts/analyze.py --block-size 2 --difficulty-file analysis/difficulty ...
Calls are logged in logs/difficulty-<run id>.jsonl. Resumable: rerunning reuses finished calls,
and problems from rounds finished later are added. An API failure stops the pass (nothing is
written for that run); rerun the same command.
"""

from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from topic_c import parsing  # noqa: E402
from topic_c.calllog import LoggedLLM, is_api_failure  # noqa: E402
from topic_c.config import MODELS, ROLE_SETTINGS  # noqa: E402
from topic_c.loop import MEASURED_TOKENS  # noqa: E402
from topic_c.mathcheck import same_answer  # noqa: E402
from topic_c.prompts import format_examples, load_prompt  # noqa: E402

NO_EXAMPLES = format_examples([])


def problems(run_dir: Path):
    cfg = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
    out = []
    for p in sorted(run_dir.glob("round_*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        for it in r["items"]:
            if it.get("status") == "valid" and it.get("oracle_answer"):
                out.append((r["round"], it))
    return cfg, out


class APIFailure(Exception):
    pass


def run_one(run_id: str, args, client=None, runs_dir: Path = ROOT / "runs", log_dir: Path = ROOT / "logs",
            out_dir: Path = ROOT / "analysis" / "difficulty"):
    cfg, items = problems(Path(runs_dir) / run_id)
    arm = cfg["arm"]
    if arm not in ("math", "medical"):
        print(f"{run_id}: arm {arm} has no difficulty measure; skipped")
        return None
    est = len(items) * args.n * MEASURED_TOKENS["solver"]
    print(f"{run_id}: {len(items)} problems x {args.n} answers = {len(items) * args.n} calls, "
          f"~{est:,} tokens (rough; medical answers are shorter)")
    if args.dry_run:
        return None
    prompt = load_prompt(f"{arm}_solver")
    llm = LoggedLLM(run_id=f"difficulty-{run_id}", log_dir=log_dir, client=client)
    settings = dict(ROLE_SETTINGS["solver"])

    def ask(rnd, it, j):
        q = it["question"]
        msgs = (prompt.render(examples=NO_EXAMPLES, problem=q) if arm == "math"
                else prompt.render(examples=NO_EXAMPLES, question=q))
        rec = llm.call(msgs, MODELS["loop"], arm=arm, condition=cfg["condition"], round=rnd, role="solver",
                       item_id=f"difficulty:{it['id']}", sample_index=j, prompt_id=prompt.prompt_id,
                       prompt_version=prompt.version, stage="difficulty", **settings)
        if is_api_failure(rec):
            raise APIFailure(f"{it['id']}: {rec['error']}")
        text = rec.get("response_text")
        return parsing.extract_boxed(text) if arm == "math" else parsing.extract_letter(text)

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = {(rnd, it["id"], j): pool.submit(ask, rnd, it, j) for rnd, it in items for j in range(args.n)}
        try:
            answers = {k: f.result() for k, f in futs.items()}
        except APIFailure as e:
            for f in futs.values():
                f.cancel()
            raise SystemExit(f"Stopped: an API call failed ({str(e)[:300]}). Nothing written for {run_id}; "
                             "rerun the same command (finished calls are reused).")
    rows = []
    for rnd, it in items:
        got = [answers[(rnd, it["id"], j)] for j in range(args.n)]
        if arm == "math":
            ok = [a is not None and same_answer(a, it["oracle_answer"]) for a in got]
        else:
            ok = [a == it["oracle_answer"] for a in got]
        row = {"run_id": run_id, "item_id": it["id"], "round": rnd, "n": args.n, "correct": sum(ok),
               "no_answer": sum(a is None for a in got), "answers": got,
               "fixed_solver": {"model": MODELS["loop"], "prompt": f"{prompt.prompt_id} {prompt.version}",
                                "examples": "none"}}
        if arm == "medical":
            row["correct_key"] = sum(a == it.get("answer_key") for a in got)
        rows.append(row)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{run_id}.jsonl"
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    acc = sum(r["correct"] for r in rows) / max(1, sum(r["n"] for r in rows))
    by_round = {}
    for r in rows:
        c, n = by_round.get(r["round"], (0, 0))
        by_round[r["round"]] = (c + r["correct"], n + r["n"])
    print(f"  fixed-Solver accuracy {acc:.0%} overall; by round: "
          + ", ".join(f"R{k} {c / n:.0%}" for k, (c, n) in sorted(by_round.items())))
    print(f"  wrote {path}")
    return rows


def main(argv=None, client=None, runs_dir: Path = ROOT / "runs", log_dir: Path = ROOT / "logs",
         out_dir: Path = ROOT / "analysis" / "difficulty"):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_ids", nargs="+")
    ap.add_argument("--n", type=int, default=4, help="answers per problem")
    ap.add_argument("--workers", type=int, default=8, help="calls in parallel")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    return {r: run_one(r, args, client=client, runs_dir=runs_dir, log_dir=log_dir, out_dir=out_dir)
            for r in args.run_ids}


if __name__ == "__main__":
    main()
