"""
Second oracle for the medical arm (decision 10b / the A2 rule): after a medical run, Qwen3.8-27B
answers every valid generated question with the medical oracle prompt, so the analysis can count
only questions where gpt-oss-120b (the loop's oracle) and Qwen agree.

    python scripts/oracle2_pass.py stage2c-medical-judge-deepinfra --dry-run
    python scripts/oracle2_pass.py main-medical-judge-deepinfra main-medical-judge-s20261023-deepinfra

Writes analysis/oracle2/<run id>.jsonl (one line per question: Qwen's letter, the loop oracle's
letter, whether they agree). The analysis uses it with --oracle2-dir analysis/oracle2. Calls are
logged in logs/oracle2-<run id>.jsonl; rerunning reuses finished calls and adds questions from
rounds finished since. An API failure stops the pass without writing results for that run.
Math runs are skipped: the A2 rule uses gpt-oss-120b alone for math.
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
from topic_c.prompts import load_prompt  # noqa: E402


class APIFailure(Exception):
    pass


def run_one(run_id, args, client=None, runs_dir=ROOT / "runs", log_dir=ROOT / "logs",
            out_dir=ROOT / "analysis" / "oracle2"):
    d = Path(runs_dir) / run_id
    cfg = json.loads((d / "config.json").read_text(encoding="utf-8"))
    if cfg["arm"] != "medical":
        print(f"{run_id}: not a medical run; skipped (math uses gpt-oss-120b alone)")
        return None
    items = []
    for p in sorted(d.glob("round_*.json")):
        r = json.loads(p.read_text(encoding="utf-8"))
        items += [(r["round"], it) for it in r["items"] if it.get("status") == "valid"]
    print(f"{run_id}: {len(items)} valid questions = {len(items)} Qwen calls")
    if args.dry_run:
        return None
    prompt = load_prompt("medical_oracle")
    llm = LoggedLLM(run_id=f"oracle2-{run_id}", log_dir=log_dir, client=client)

    def ask(rnd, it):
        rec = llm.call(prompt.render(question=it["question"]), MODELS["second_judge"], arm="medical",
                       condition=cfg["condition"], round=rnd, role="second_judge", item_id=f"oracle2:{it['id']}",
                       prompt_id=prompt.prompt_id, prompt_version=prompt.version, stage="oracle2",
                       **ROLE_SETTINGS["second_judge"])
        if is_api_failure(rec):
            raise APIFailure(f"{it['id']}: {rec['error']}")
        return parsing.extract_letter(rec.get("response_text"))

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futs = {it["id"]: pool.submit(ask, rnd, it) for rnd, it in items}
        try:
            got = {k: f.result() for k, f in futs.items()}
        except APIFailure as e:
            for f in futs.values():
                f.cancel()
            raise SystemExit(f"Stopped: an API call failed ({str(e)[:300]}). Nothing written for {run_id}; "
                             "rerun the same command.")
    rows = []
    for rnd, it in items:
        q = got[it["id"]]
        o = it.get("oracle_answer")
        rows.append({"run_id": run_id, "item_id": it["id"], "round": rnd, "oracle2": q, "oracle": o,
                     "agree": q is not None and q == o, "model": MODELS["second_judge"]})
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{run_id}.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    agree = sum(r["agree"] for r in rows)
    print(f"  the two oracles agree on {agree} of {len(rows)} questions ({len(rows) - agree} would be dropped)")
    print(f"  wrote {path}")
    return rows


def main(argv=None, client=None, runs_dir=ROOT / "runs", log_dir=ROOT / "logs", out_dir=ROOT / "analysis" / "oracle2"):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run_ids", nargs="+")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    return {r: run_one(r, args, client, runs_dir, log_dir, out_dir) for r in args.run_ids}


if __name__ == "__main__":
    main()
