"""Start the model-selection analysis (row 57) so that it does not depend on this PC.

    modal deploy gpu/roles_app.py
    python gpu/roles_launch.py --preset full --run-id roles1

All four models start at once, each on its own GPU. Same run id = finished tasks are skipped.
Watch: modal app logs topic-c-roles.  Stop: modal app stop topic-c-roles.
"""
import argparse
import sys
from pathlib import Path

import modal

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))   # so "gpu" imports when run as a script
from gpu.roles_core import CANDIDATES, ROW57_MODELS  # noqa: E402,F401

NEW_VLLM = {"olmo-3-7b-think"}


def lookup(name):
    try:
        return modal.Function.from_name("topic-c-roles", name)
    except AttributeError:                                   # older modal clients
        return modal.Function.lookup("topic-c-roles", name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", default="full", choices=["smoke", "smoke_judge", "full", "math_judge_smoke", "math_judge"])
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--models", default=",".join(ROW57_MODELS))
    a = ap.parse_args()
    for k in a.models.split(","):
        fn = lookup("run_model_new" if k in NEW_VLLM else "run_model")
        call = fn.spawn(k, a.preset, a.run_id)
        print(f"Started {k} (call {call.object_id})")
    print(f"Run {a.run_id} is on Modal; you can close this window and switch off the PC.")


if __name__ == "__main__":
    main()
