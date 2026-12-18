"""
Retrospective model-selection analysis on Modal (decision record row 57). One A100 80GB per candidate model;
the candidates run in parallel. Rules and helpers: gpu/roles_core.py.

    modal deploy gpu/roles_app.py
    modal run gpu/roles_app.py --preset smoke                         # ~15-25 min, all four models, keep the PC on
    python gpu/roles_launch.py --preset full --run-id roles1          # the real run; the PC can then be switched off
    python gpu/roles_report.py roles_results/roles1                   # after downloading (see gpu/README.md)

Results go to the Modal volume (roles/<run_id>/<model>/...) as each task finishes; running again with the same
run id skips finished tasks.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PRESETS = {"smoke": dict(judge_per_class=3, solver_per_set=4, challenger=3),
           "full": dict(judge_per_class=100, solver_per_set=100, challenger=0),   # Challenger dropped for budget (Revision 2)
           "smoke_judge": dict(judge_per_class=3, solver_per_set=0, challenger=0),
           # weak-judge measurement: maths judge replies only (same 200 as row 57's maths judge test)
           "math_judge_smoke": dict(judge_per_class=3, solver_per_set=0, challenger=0, domains=("math",)),
           "math_judge": dict(judge_per_class=100, solver_per_set=0, challenger=0, domains=("math",))}
# vLLM 0.11.0 is the version used for every earlier GPU step; Olmo 3 support is listed in vLLM's 0.11.1 docs,
# so the Olmo model runs on 0.11.1 (the smoke test checks both).
NEW_VLLM = {"olmo-3-7b-think", "smollm3-3b"}
# Spend guard (Revision 2): each model's container is stopped after 80 min. A task finished before that is kept;
# a model that does not finish both tests is reported as not completed, not guessed.
TIMEOUT_S = 45 * 60   # was 80 min for row 57's full run; 45 min caps the weak-judge measurement (19 Dec 2026)


def _image(vllm_version: str):
    return (modal.Image.debian_slim(python_version="3.12")
            .pip_install(f"vllm=={vllm_version}", "openai>=1.55,<2", "transformers==4.57.1", "sympy",
                         "huggingface_hub<1.0", "requests")
            .env({"HF_HOME": "/cache/hf", "VLLM_LOGGING_LEVEL": "WARNING", "PYTHONPATH": "/root"})
            .add_local_dir(ROOT / "topic_c", "/root/topic_c")
            .add_local_dir(ROOT / "prompts", "/root/prompts")
            .add_local_dir(ROOT / "data" / "roles", "/root/data/roles")
            .add_local_file(HERE / "pilot_core.py", "/root/gpu/pilot_core.py")
            .add_local_file(HERE / "roles_core.py", "/root/gpu/roles_core.py")
            .add_local_file(HERE / "__init__.py", "/root/gpu/__init__.py"))


app = modal.App("topic-c-roles")
volume = modal.Volume.from_name("topic-c-cache", create_if_missing=True)


def _select(samples: dict, cfg: dict) -> tuple:
    """Deterministic subset for a preset (the full preset takes everything)."""
    judge, solver = [], []
    for dom in cfg.get("domains", ("math", "medical")):
        for right in (True, False):
            judge += [x for x in samples["judge"] if x["domain"] == dom and x["reply_right"] == right][:cfg["judge_per_class"]]
    for s in sorted({x["set"] for x in samples["solver"]}):
        solver += [x for x in samples["solver"] if x["set"] == s][:cfg["solver_per_set"]]
    return judge, solver


def _run(model_key: str, preset: str, run_id: str):
    import concurrent.futures as cf
    import subprocess
    import urllib.request

    from openai import OpenAI
    from transformers import AutoTokenizer

    from gpu import roles_core as R
    from topic_c.prompts import load_prompt
    from topic_c.sandbox import run_program

    cfg = PRESETS[preset]
    m = R.CANDIDATES[model_key]
    out = Path(f"/cache/roles/{run_id}/{model_key}")
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    proc = subprocess.Popen(["vllm", "serve", m["hf"], "--port", "8000", "--gpu-memory-utilization", str(m["mem"]),
                             "--max-model-len", str(m["max_len"])])
    for _ in range(360):                                             # up to 60 min (large downloads)
        try:
            urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=5)
            break
        except Exception:                                            # noqa: BLE001
            if proc.poll() is not None:
                raise RuntimeError(f"{model_key}: vLLM exited during start-up; see the log above")
            time.sleep(10)
    volume.commit()
    load_s = time.time() - t0
    print(f"[{model_key}] server ready after {load_s / 60:.1f} min")
    cli = OpenAI(base_url="http://127.0.0.1:8000/v1", api_key="x", timeout=3600)

    tt = bool(m.get("think_tags"))
    temps = m.get("temperature", R.TEMPERATURE)
    print(f"[{model_key}] temperatures: {temps}")
    try:                                                             # sampling defaults vLLM takes from the model
        from huggingface_hub import hf_hub_download
        gc = json.loads(Path(hf_hub_download(m["hf"], "generation_config.json")).read_text())
        print(f"[{model_key}] model generation_config (temperature is overridden per role): {json.dumps(gc)}")
    except Exception as e:                                           # noqa: BLE001
        print(f"[{model_key}] no generation_config.json ({e})")
    if tt:                                                           # show what the model actually receives
        tok = AutoTokenizer.from_pretrained(m["hf"])
        demo = [{"role": "system", "content": "SYS"}, {"role": "user", "content": "USER"}]
        demo = R.merge_system(demo) if model_key == "phi-4-reasoning" else demo
        print(f"[{model_key}] rendered chat template: "
              + tok.apply_chat_template(demo, tokenize=False, add_generation_prompt=True,
                                        **m.get("chat_kwargs", {}))[:1500].replace("\n", " | "))

    def call(messages, role):
        msgs = R.merge_system(messages) if model_key == "phi-4-reasoning" else messages
        kw = {"reasoning_effort": m["reasoning_effort"]} if m["reasoning_effort"] else {}
        if m.get("chat_kwargs"):
            kw["extra_body"] = {"chat_template_kwargs": m["chat_kwargs"]}
        for attempt in range(3):
            try:
                r = cli.chat.completions.create(model=m["hf"], messages=msgs, temperature=temps[role],
                                                max_tokens=R.MAX_TOKENS, **kw)
                c = r.choices[0]
                return {"text": c.message.content, "finish": c.finish_reason,
                        "out_tokens": getattr(r.usage, "completion_tokens", None)}
            except Exception as e:                                   # noqa: BLE001
                print(f"[{model_key}] call failed ({e}); retrying")
                time.sleep(5 * (attempt + 1))
        return {"text": None, "finish": "error", "out_tokens": None}

    samples = json.loads(Path("/root/data/roles/role_samples.json").read_text(encoding="utf-8"))
    judge_items, solver_items = _select(samples, cfg)
    p = {k: load_prompt(k) for k in ("math_judge", "medical_judge", "math_solver", "medical_solver", "math_challenger")}
    summary_p = out / "summary.json"
    summary = json.loads(summary_p.read_text()) if summary_p.exists() else {"model": model_key, "hf": m["hf"],
                                                                            "preset": preset, "tasks": {}}
    summary["load_seconds"] = load_s

    def task(name, items, make, grade):
        if name in summary["tasks"]:
            print(f"[{model_key}] {name}: already done, skipped")
            return
        t = time.time()
        with cf.ThreadPoolExecutor(64) as ex:
            replies = list(ex.map(lambda it: call(make(it), "judge" if name == "judge" else
                                                  "challenger" if name == "challenger" else "solver"), items))
        secs = time.time() - t
        rows = [{**{k: v for k, v in it.items() if k not in ("question", "reply")}, **rep, **grade(it, rep)}
                for it, rep in zip(items, replies)]
        (out / f"{name}.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
        summary["tasks"][name] = {"n": len(items), "seconds": secs,
                                  "cut_off": sum(r["finish"] == "length" for r in rows),
                                  "errors": sum(r["finish"] == "error" for r in rows),
                                  "mean_out_tokens": round(sum(r["out_tokens"] or 0 for r in rows) / max(len(rows), 1)),
                                  "finished_without_think_close": sum(1 for r in rows if tt and r["finish"] == "stop"
                                                                      and "</think>" not in (r["text"] or ""))}
        summary_p.write_text(json.dumps(summary, indent=1))
        volume.commit()
        print(f"[{model_key}] {name}: {len(items)} in {secs / 60:.1f} min; " + json.dumps(summary["tasks"][name]))

    task("judge", judge_items,
         lambda it: (p["math_judge"].render(problem=it["question"], solution=it["reply"]) if it["domain"] == "math"
                     else p["medical_judge"].render(question=it["question"], solution=it["reply"])),
         lambda it, rep: {"verdict": R.judge_verdict(rep["text"], it["domain"], tt)})
    task("solver", solver_items,
         lambda it: (p["math_solver"].render(examples="(none yet)", problem=it["question"]) if it["domain"] == "math"
                     else p["medical_solver"].render(examples="(none yet)", question=it["question"])),
         lambda it, rep: {"correct": R.solver_correct(rep["text"], it["gold"], it["domain"], tt)})
    ch = [{"id": f"c{i:03d}"} for i in range(cfg["challenger"])]
    msgs = p["math_challenger"].render(history="(none yet)", feedback="(no feedback yet)")

    def ch_grade(it, rep):
        s = R.challenger_summary([rep["text"]], run_program, tt)
        return {"usable": s["usable"] == 1.0, "program_agrees": s["program_agrees"] == 1.0}
    task("challenger", ch, lambda it: msgs, ch_grade)
    summary["total_seconds"] = time.time() - t0
    summary_p.write_text(json.dumps(summary, indent=1))
    volume.commit()
    proc.terminate()
    return summary


@app.function(image=_image("0.11.0"), gpu="A100-80GB", volumes={"/cache": volume}, timeout=TIMEOUT_S)
def run_model(model_key: str, preset: str, run_id: str):
    return _run(model_key, preset, run_id)


@app.function(image=_image("0.11.1"), gpu="A100-80GB", volumes={"/cache": volume}, timeout=TIMEOUT_S)
def run_model_new(model_key: str, preset: str, run_id: str):
    return _run(model_key, preset, run_id)


def fn_for(model_key: str):
    return run_model_new if model_key in NEW_VLLM else run_model


@app.local_entrypoint()
def main(preset: str = "smoke", run_id: str = "", models: str = ""):
    from gpu.roles_core import CANDIDATES
    rid = run_id or f"roles-{preset}-{time.strftime('%Y%m%d-%H%M')}"
    from gpu.roles_core import ROW57_MODELS
    keys = [k for k in (models.split(",") if models else ROW57_MODELS)]
    print(f"Run id: {rid}; models: {keys}")
    calls = [(k, fn_for(k).spawn(k, preset, rid)) for k in keys]
    for k, c in calls:
        try:
            s = c.get()
            print(f"{k}: done in {s['total_seconds'] / 60:.1f} min; tasks {json.dumps(s['tasks'])}")
        except Exception as e:                                       # noqa: BLE001
            print(f"{k}: FAILED: {e}")
    print(f"Download: see gpu/README.md (roles); run id {rid}")
