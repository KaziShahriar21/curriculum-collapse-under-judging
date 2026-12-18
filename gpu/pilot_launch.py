"""Start the training pilot so that it does not depend on this PC (row 52).

`modal run --detach` was not enough: pilot1 received a cancellation signal from the client about a minute after the
local terminal was closed (log, 11 Dec 2026 19:44:58 UTC) and stopped during the judge condition's first iteration.
Here the app is deployed and the function is spawned on Modal; once this script ends, nothing on the PC is needed.

    modal deploy gpu/pilot_app.py
    python gpu/pilot_launch.py --preset pilot --max-hours 6 --run-id pilot1

Same run id = resume from the last saved stage. Watch: modal app logs topic-c-pilot.  Stop: modal app stop topic-c-pilot.
"""
import argparse

import modal


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", default="pilot", choices=["smoke", "pilot", "med_smoke", "med_pilot"])
    ap.add_argument("--max-hours", type=float, default=4.5)   # credit left after the maths pilot: about 4.9 GPU-hours
    ap.add_argument("--run-id", required=True)
    a = ap.parse_args()
    try:
        fn = modal.Function.from_name("topic-c-pilot", "pilot")
    except AttributeError:                                   # older modal clients
        fn = modal.Function.lookup("topic-c-pilot", "pilot")
    call = fn.spawn(a.preset, a.max_hours, a.run_id)
    print(f"Started run {a.run_id} on Modal (call {call.object_id}). You can close this window and switch off the PC.")
    print("Progress: modal volume get topic-c-cache pilot/%s/metrics.jsonl . --force   then   Get-Content metrics.jsonl"
          % a.run_id)
    print("Logs: modal app logs topic-c-pilot      Stop: modal app stop topic-c-pilot")


if __name__ == "__main__":
    main()
