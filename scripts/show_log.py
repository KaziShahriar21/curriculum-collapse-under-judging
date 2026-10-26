"""
Print a call log in readable form, so reviewers can read what the model replied.

    python scripts/show_log.py logs/stage0-prompt-check.jsonl
    python scripts/show_log.py logs/stage0-prompt-check.jsonl --prompt math_judge
    python scripts/show_log.py logs/stage0-eval-steps.jsonl --full
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from topic_c.calllog import read_log  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("log")
    ap.add_argument("--prompt", default=None, help="only this prompt_id")
    ap.add_argument("--full", action="store_true", help="show whole replies (default: first 1500 characters)")
    args = ap.parse_args(argv)
    for r in read_log(args.log):
        if args.prompt and r.get("prompt_id") != args.prompt:
            continue
        reply = r.get("response_text") or ""
        if not args.full and len(reply) > 1500:
            reply = reply[:1500] + f"\n... [{len(reply) - 1500} more characters; use --full]"
        print("=" * 80)
        print(f"{r.get('prompt_id')}  |  {r.get('role')}  |  asked {r.get('model_requested')}  "
              f"|  got {r.get('model_returned')}  |  finish: {r.get('finish_reason')}  "
              f"|  tokens: {(r.get('usage') or {}).get('total_tokens')}")
        if r.get("error"):
            print(f"ERROR: {r['error']}")
        print("-" * 80)
        print(reply)
    print("=" * 80)


if __name__ == "__main__":
    main()
