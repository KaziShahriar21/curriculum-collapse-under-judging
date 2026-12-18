"""
A2 maths on the set the decision record named (row 53): the oracle (gpt-oss-120b on DeepInfra, the study's oracle
prompt and settings) on 100 MATH-500 problems drawn at random with seed 20261209. Pass mark 90%, as in A2.

    python scripts/a2_math500.py prepare    # downloads MATH-500 once, freezes the sample (file hash recorded)
    python scripts/a2_math500.py run        # 100 oracle calls on DeepInfra (cents); reuses finished calls
    python scripts/a2_math500.py score      # writes docs/A2_MATH500.md

Then the H1 maths verdict under this reading:  python scripts/analyze.py --fix-answer-format
  --oracle-passed-a2-math yes|no --out-dir analysis/a2_math500 ...   (yes only if this check passes)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.loop_hand_check import pct, wilson  # noqa: E402
from scripts.stage3_checks import Runner  # noqa: E402
from topic_c import parsing, providers  # noqa: E402
from topic_c.mathcheck import same_answer  # noqa: E402
from topic_c.prompts import load_prompt  # noqa: E402

URL = "https://huggingface.co/datasets/HuggingFaceH4/MATH-500/resolve/main/test.jsonl"
SEED, N, PASS = 20261209, 100, 0.90


def paths(root: Path):
    return root / "data" / "raw" / "math500_test.jsonl", root / "data" / "splits" / "math500_a2_sample.json"


def prepare(root: Path = ROOT, fetch=None):
    raw, split = paths(root)
    if split.exists():
        raise SystemExit(f"{split} already exists: the sample is drawn once.")
    if not raw.exists():
        raw.parent.mkdir(parents=True, exist_ok=True)
        data = (fetch or (lambda u: urllib.request.urlopen(u, timeout=120).read()))(URL)
        raw.write_bytes(data)
    sha = hashlib.sha256(raw.read_bytes()).hexdigest()
    rows = [json.loads(l) for l in raw.read_text(encoding="utf-8").splitlines() if l.strip()]
    pick = random.Random(SEED).sample(range(len(rows)), N)
    sample = [{"_id": rows[i].get("unique_id", str(i)), "problem": rows[i]["problem"], "answer": rows[i]["answer"],
               "level": rows[i].get("level"), "subject": rows[i].get("subject")} for i in pick]
    split.parent.mkdir(parents=True, exist_ok=True)
    split.write_text(json.dumps({"source": URL, "source_sha256": sha, "seed": SEED, "n": N, "items": sample},
                                indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"MATH-500: {len(rows)} problems, file sha256 {sha}. Froze {N} at {split}. Record the hash in row 53.")
    return sample


def run(root: Path = ROOT, client=None, workers: int = 8):
    _, split = paths(root)
    items = json.loads(split.read_text(encoding="utf-8"))["items"]
    p = load_prompt("math_oracle")
    jobs = [{"key": q["_id"], "model": "oracle", "role": "oracle", "prompt": p, "arm": "math",
             "messages": p.render(problem=q["problem"]), "item_id": f"a2-math500:{q['_id']}"} for q in items]
    out = Runner(providers.run_name("a2-math500"), client, root / "logs", workers).run(jobs)
    res = [{"id": q["_id"], "gold": q["answer"], "level": q.get("level"), "oracle": parsing.extract_boxed(out[q["_id"]])}
           for q in items]
    (root / "analysis").mkdir(exist_ok=True)
    (root / "analysis" / "a2_math500.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(res)} oracle answers saved. Next: python scripts/a2_math500.py score")
    return res


def score(root: Path = ROOT):
    res = json.loads((root / "analysis" / "a2_math500.json").read_text(encoding="utf-8"))
    for r in res:
        r["right"] = bool(same_answer(r["oracle"], r["gold"]))
    k, n = sum(r["right"] for r in res), len(res)
    lo, hi = wilson(k, n)
    none = sum(r["oracle"] is None for r in res)
    by_level = {}
    for r in res:
        by_level.setdefault(r["level"], []).append(r["right"])
    verdict = "PASS" if k / n >= PASS else "FAIL"
    L = ["# A2 maths on MATH-500, the set the decision record named (row 53)", "",
         f"Oracle gpt-oss-120b on DeepInfra, study prompt and settings, {n} problems (seed {SEED}), corrected matcher.", "",
         f"**Right: {k} of {n} = {pct(k / n)} (95% Wilson {pct(lo)} to {pct(hi)}); pass mark 90%: {verdict}.** "
         f"No answer: {none}.", "",
         "By MATH level: " + "; ".join(f"level {lv}: {sum(v)} of {len(v)}" for lv, v in sorted(by_level.items(), key=lambda x: str(x[0]))) + ".", "",
         "As-run A2 maths (AIME) stays primary. Report H1 for maths under both readings."]
    print("\n".join(L))
    (root / "docs" / "A2_MATH500.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    return {"right": k, "n": n, "verdict": verdict}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["prepare", "run", "score"])
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(argv)
    return {"prepare": prepare, "run": lambda: run(workers=a.workers), "score": score}[a.step]()


if __name__ == "__main__":
    main()
