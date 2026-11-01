"""
Make a 5-pair JudgeBench file for the Stage 1 smoke test (A18), with at least one pair
from each source group, because JudgeBench's report divides by the number of pairs
in each group (mmlu-pro, livebench-reasoning, livebench-math, livecodebench).

Run from inside the JudgeBench folder:
    python <path to our repo>/scripts/judgebench_smoke_pairs.py
Writes data/stage1_smoke5.jsonl (fixed random seed, so everyone gets the same 5 pairs).
"""
import json
import random
from pathlib import Path

SRC = Path("data/dataset=judgebench,response_model=gpt-4o-2024-05-13.jsonl")
OUT = Path("data/stage1_smoke5.jsonl")
GROUPS = ["mmlu-pro", "livebench-reasoning", "livebench-math", "livecodebench"]

if not SRC.exists():
    raise SystemExit(f"{SRC} not found. Run this from inside the JudgeBench folder.")
rows = [json.loads(l) for l in SRC.open(encoding="utf-8")]
rng = random.Random(20261022)
picked = [rng.choice([r for r in rows if r["source"].startswith(g)]) for g in GROUPS]
rest = [r for r in rows if r not in picked]
picked.append(rng.choice(rest))
OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in picked), encoding="utf-8")
print(f"Wrote {OUT} with {len(picked)} pairs:", [r["source"] for r in picked])
