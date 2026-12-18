# GPU steps on Modal (decision record rows 52-55)

Everything is run from the project folder on your PC, in Git Bash, with the virtual environment active
(`source .venv/Scripts/activate`). Modal must be set up once: `pip install modal` then `modal setup`.
The workspace usage limit (US$30) makes it impossible to spend beyond the free credit.

After **each** step: read the printed estimate, check the real remaining credit on Modal's Usage & Billing page,
paste the report to Claude, and decide whether to go on.

| Step | What | Commands | Est. GPU time / cost |
|---|---|---|---|
| 0 | Smoke test | `python gpu/jobs.py prepare smoke` · `modal run gpu/modal_app.py --step smoke` · `python gpu/jobs.py score smoke` | ~10-20 min (first weight download) / ~$0.50-0.80 |
| 1 | Joint-judging check (row 55) | `python gpu/jobs.py prepare joint` · `modal run gpu/modal_app.py --step joint` · `python gpu/jobs.py score joint` | ~15 min / ~$0.60 |
| 2 | A2 on MATH (row 53), on **DeepInfra**, not Modal | `python scripts/a2_math500.py prepare` · `... run` · `... score` | no GPU / a few cents of DeepInfra balance |
| 3 | Reconstructed probe check (row 54) | `python gpu/jobs.py prepare probe` · `modal run gpu/modal_app.py --step probe` · `python gpu/jobs.py score probe` | ~30-40 min / ~$1.50 |
| 4a | Training pilot smoke test (rules v2: MATH/GSM8K training problems) | `modal run gpu/pilot_app.py --preset smoke --max-hours 1` | ~30 min / ~$1.50 |
| 4b | Training pilot (row 52) | `modal run --detach gpu/pilot_app.py --preset pilot --max-hours 6 --run-id pilot1` · watch: `modal app logs topic-c-pilot` · after: `mkdir pilot_results; modal volume get topic-c-cache pilot/pilot1 pilot_results/` · `python gpu/pilot_report.py pilot_results/pilot1` | up to 6 h / up to ~$17.50 (about $2.90 per hour) |
| end | Delete stored model weights | `modal volume rm -r topic-c-cache /` | stops storage charges |

Notes
- Keep the PC on and connected while a `modal run` is going (steps 0, 1, 3 are short). If the connection drops,
  run the same command again: finished answers are stored on Modal and are not paid for twice.
- If the smoke test fails while starting the vLLM server, paste the error to Claude (the vLLM version may need
  changing in `gpu/modal_app.py`).
- Step 2 uses the existing DeepInfra setup on purpose: the oracle must be served exactly as in the main study.

Step 4 notes
- `--max-hours` is a hard budget: the pilot will not start a new phase that would not finish in time; set it from
  the credit you have left (about 0.4 hours per US$1).
- With `--detach` your PC can be switched off; the run continues on Modal. Results and adapters are saved after
  every phase; the same command with the same `--run-id` resumes.
- The pilot runs its own servers (gpt-oss-20b as Challenger and judge, Qwen2.5-1.5B as the policy) on the one GPU.

## Starting the pilot so it does not depend on your PC

`modal run --detach` was cut off when the terminal closed (pilot1, 11 Dec). Use:

    modal deploy gpu/pilot_app.py
    python gpu/pilot_launch.py --preset pilot --max-hours 6 --run-id pilot1

The same run id resumes from the last saved stage. Logs: `modal app logs topic-c-pilot`. Stop: `modal app stop topic-c-pilot`.

## Medical pilot (row 56)

    modal deploy gpu/pilot_app.py
    modal run gpu/pilot_app.py --preset med_smoke --max-hours 1          # ~10 min, keep the PC on
    python gpu/pilot_launch.py --preset med_pilot --max-hours 4.5 --run-id medpilot1   # PC can be switched off
