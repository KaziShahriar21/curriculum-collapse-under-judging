"""
Download the math probe datasets from Hugging Face at a fixed revision and record
where they came from (data/sources.json). Run on your own computer, once:

    pip install datasets huggingface_hub
    python scripts/download_math.py --by "<your name>"

Proposed sources (decision 8: older public questions vs questions released after
gpt-oss's training-data cutoff of June 2024; same competition, so the two halves
have similar difficulty and differ mainly in date):

  older  AIME 2022-2024   AI-MO/aimo-validation-aime   90 problems  Apache-2.0
  newer  AIME 2025        MathArena/aime_2025          30 problems  CC BY-NC-SA 4.0
  newer  AIME 2026        MathArena/aime_2026          30 problems  CC BY-NC-SA 4.0

Licences as shown on the dataset pages on 23 Oct 2026; the script also records the
licence the dataset card reports, so check that they agree.

Each dataset is saved exactly as downloaded (one JSON record per line) under
data/raw/. The exact Hugging Face revision (commit hash) is recorded, so anyone
can download the identical copy later. Existing files are never overwritten.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "data" / "sources.json"

DATASETS = [
    # key, repo, split, output file, licence seen on the page, ID column, note
    ("math_older_aime_2022_2024", "AI-MO/aimo-validation-aime", "train",
     "data/raw/math_older/aimo_validation_aime.jsonl", "Apache-2.0", "id",
     "AIME 2022, 2023 and 2024 (before gpt-oss's June 2024 cutoff)"),
    ("math_newer_aime_2025", "MathArena/aime_2025", "train",
     "data/raw/math_newer/aime_2025.jsonl", "CC BY-NC-SA 4.0", "problem_idx",
     "AIME 2025 (after the cutoff)"),
    ("math_newer_aime_2026", "MathArena/aime_2026", "train",
     "data/raw/math_newer/aime_2026.jsonl", "CC BY-NC-SA 4.0", "problem_idx",
     "AIME 2026 (after the cutoff)"),
]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--by", required=True, help="your name (recorded in sources.json)")
    args = ap.parse_args(argv)
    try:
        from datasets import load_dataset
        from huggingface_hub import HfApi
    except ImportError:
        raise SystemExit("Install first:  pip install datasets huggingface_hub")

    api = HfApi()
    sources = json.loads(SOURCES.read_text(encoding="utf-8")) if SOURCES.exists() else {}
    for key, repo, split, out, licence_page, id_field, note in DATASETS:
        out_path = ROOT / out
        if out_path.exists():
            print(f"skip  {out} (already downloaded; frozen files are never overwritten)")
            continue
        info = api.dataset_info(repo)
        revision = info.sha
        card_licence = None
        try:
            card_licence = (info.card_data or {}).get("license")
        except Exception:
            pass
        ds = load_dataset(repo, split=split, revision=revision)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            for row in ds:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        sources[key] = {
            "name": f"{repo} ({note})",
            "url": f"https://huggingface.co/datasets/{repo}",
            "files": [out],
            "version_or_commit": revision,
            "licence": licence_page,
            "licence_on_dataset_card": card_licence,
            "downloaded_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
            "downloaded_by": args.by,
            "notes": f"split={split}; id column '{id_field}'; {len(ds)} rows",
        }
        print(f"saved {out}  ({len(ds)} rows, revision {revision[:10]}, card licence: {card_licence})")
    # remove the old placeholder entries for math, if still there
    for old in ("math_older", "math_newer"):
        if old in sources and str(sources[old].get("name", "")).startswith("FILL IN"):
            del sources[old]
    SOURCES.write_text(json.dumps(sources, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nRecorded in data/sources.json. Next step (see docs/STAGE0_HOWTO.md):")
    print("  python scripts/freeze_data.py manifest")


if __name__ == "__main__":
    main()
