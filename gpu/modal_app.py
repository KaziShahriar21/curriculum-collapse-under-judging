"""
Run a jobs file on one Modal A100 80GB GPU with vLLM (decision record row 52). Free within the Starter plan's
credit; the workspace usage limit (US$30) stops anything beyond it.

    modal run gpu/modal_app.py --step smoke            # ~10 min, checks everything works
    modal run gpu/modal_app.py --step joint            # row 55
    modal run gpu/modal_app.py --step probe            # row 54
    modal volume rm -r topic-c-cache /                 # at the very end: delete stored model weights

Reads gpu_jobs/<step>.jsonl (made by `python gpu/jobs.py prepare <step>`), writes gpu_out/<step>.jsonl, and
prints the GPU time and an estimated cost. Finished answers are saved on the Modal volume as they arrive, so a
rerun after an interruption continues where it stopped instead of paying again.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import modal

MODEL = "openai/gpt-oss-20b"
VLLM_VERSION = "0.11.0"            # supports gpt-oss on A100; change only if the smoke test fails to start
GPU = "A100-80GB"
DOLLARS_PER_SECOND = 0.000694      # Modal list price for A100-80GB (Dec 2026); estimate only

app = modal.App("topic-c-gpu")
image = (modal.Image.debian_slim(python_version="3.12")
         .pip_install(f"vllm=={VLLM_VERSION}", "openai>=1.55,<2", "transformers==4.57.1", "huggingface_hub<1.0")
         .env({"HF_HOME": "/cache/hf", "VLLM_LOGGING_LEVEL": "WARNING"}))
volume = modal.Volume.from_name("topic-c-cache", create_if_missing=True)


@app.function(image=image, gpu=GPU, volumes={"/cache": volume}, timeout=4 * 3600)
def infer(step: str, jobs: list, model: str = MODEL, concurrency: int = 64, max_model_len: int = 32768) -> dict:
    import asyncio
    import subprocess
    import urllib.request

    t0 = time.time()
    done_path = Path(f"/cache/out/{step}.jsonl")
    done_path.parent.mkdir(parents=True, exist_ok=True)
    done = {}
    if done_path.exists():
        for line in done_path.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                if not r.get("error"):
                    done[r["key"]] = r
            except json.JSONDecodeError:
                pass
    todo = [j for j in jobs if j["key"] not in done]
    print(f"{len(jobs)} jobs, {len(done)} already done, {len(todo)} to run")
    if todo:
        server = subprocess.Popen(["vllm", "serve", model, "--port", "8000", "--max-model-len", str(max_model_len),
                                   "--gpu-memory-utilization", "0.90"])
        for _ in range(240):                                   # up to 40 min for the first weight download
            try:
                urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=5)
                break
            except Exception:
                if server.poll() is not None:
                    raise RuntimeError("vLLM server exited during start-up; see the log above")
                time.sleep(10)
        else:
            raise RuntimeError("vLLM server did not start within 40 minutes")
        volume.commit()                                        # keep the downloaded weights
        print(f"server ready after {time.time() - t0:.0f} s")

        from openai import AsyncOpenAI
        client = AsyncOpenAI(base_url="http://127.0.0.1:8000/v1", api_key="local", timeout=1800)
        sem = asyncio.Semaphore(concurrency)
        f = done_path.open("a", encoding="utf-8")
        n_done = [0]

        async def one(j):
            async with sem:
                rec = {"key": j["key"], "text": None, "finish_reason": None, "usage": None, "error": None}
                for attempt in range(3):
                    try:
                        r = await client.chat.completions.create(
                            model=model, messages=j["messages"], temperature=j["temperature"],
                            max_tokens=j["max_tokens"], reasoning_effort=j.get("reasoning_effort", "medium"))
                        c = r.choices[0]
                        rec.update(text=c.message.content, finish_reason=c.finish_reason, error=None,
                                   usage={"prompt_tokens": r.usage.prompt_tokens, "completion_tokens": r.usage.completion_tokens})
                        break
                    except Exception as e:                     # noqa: BLE001
                        rec["error"] = f"{type(e).__name__}: {str(e)[:300]}"
                        await asyncio.sleep(5 * (attempt + 1))
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                done[j["key"]] = rec
                n_done[0] += 1
                if n_done[0] % 100 == 0:
                    print(f"  {n_done[0]}/{len(todo)} done, {time.time() - t0:.0f} s")
                    volume.commit()

        async def run_all():
            await asyncio.gather(*(one(j) for j in todo))

        asyncio.run(run_all())
        f.close()
        volume.commit()
        server.terminate()
    seconds = time.time() - t0
    return {"outputs": [done[j["key"]] for j in jobs if j["key"] in done], "seconds": seconds}


@app.local_entrypoint()
def main(step: str, model: str = MODEL, concurrency: int = 64):
    root = Path(__file__).resolve().parent.parent
    jobs_path, out_path = root / "gpu_jobs" / f"{step}.jsonl", root / "gpu_out" / f"{step}.jsonl"
    if not jobs_path.exists():
        raise SystemExit(f"{jobs_path} not found: run `python gpu/jobs.py prepare {step}` first.")
    jobs = [json.loads(l) for l in jobs_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    res = infer.remote(step, jobs, model, concurrency)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as f:
        for r in res["outputs"]:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    errors = sum(1 for r in res["outputs"] if r.get("error"))
    print(f"\nWrote {len(res['outputs'])} outputs ({errors} with errors) to {out_path}.")
    print(f"GPU time {res['seconds'] / 60:.1f} min; estimated cost US${res['seconds'] * DOLLARS_PER_SECOND:.2f} "
          "(check the real figure on Modal's Usage & Billing page).")
    print(f"Next: python gpu/jobs.py score {step}")
