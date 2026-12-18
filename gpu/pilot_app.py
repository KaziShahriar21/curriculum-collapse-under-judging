"""
Training pilot on one Modal A100 80GB (decision record row 52). Rules: gpu/pilot_core.py (PILOT_RULES).

    modal run gpu/pilot_app.py --preset smoke                       # ~20 min, checks the whole pipeline
    modal run --detach gpu/pilot_app.py --preset pilot --max-hours 6  # the real run; your PC can be switched off
    modal app logs topic-c-pilot                                     # watch progress (any time)
    mkdir pilot_results; modal volume get topic-c-cache pilot/<run_id> pilot_results/       # download results when it has finished
    python gpu/pilot_report.py pilot_results/<run_id>                # the report to paste to Claude

Everything is written to the Modal volume as it goes (metrics, per-problem results, adapters after every
iteration). Running the same command again resumes after the last finished phase. The run stops itself before
--max-hours, so it cannot use more credit than you allow (the workspace usage limit is the hard cap).
"""
from __future__ import annotations

import json
import os
import random
import time
from pathlib import Path

import modal

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
JUDGE_MODEL = "openai/gpt-oss-20b"
POLICY_MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
VLLM_VERSION = "0.11.0"
DOLLARS_PER_SECOND = 0.000694
MATH500_URL = "https://huggingface.co/datasets/HuggingFaceH4/MATH-500/resolve/main/test.jsonl"
GSM8K_URL = "https://huggingface.co/datasets/openai/gsm8k/resolve/main/main/test-00000-of-00001.parquet"
GSM8K_TRAIN_URL = "https://huggingface.co/datasets/openai/gsm8k/resolve/main/main/train-00000-of-00001.parquet"
MATH_SUBJECTS = ["algebra", "counting_and_probability", "geometry", "intermediate_algebra", "number_theory",
                 "prealgebra", "precalculus"]
MATH_TRAIN_URLS = [  # first that works; same files (MATH training split, Hendrycks et al. 2021), parquet per subject
    "https://huggingface.co/datasets/EleutherAI/hendrycks_math/resolve/main/{s}/train-00000-of-00001.parquet",
    "https://huggingface.co/datasets/DigitalLearningGmbH/MATH-lighteval/resolve/main/{s}/train-00000-of-00001.parquet",
]

PRESETS = {
    "smoke": dict(pool_calls=24, iterations=1, per_iter=8, held_out=4, filter_samples=10, group=4, problems_per_step=4,
                  epochs=1, max_steps=2, micro=4, bench_n=20, held_samples=2, max_new_tokens=1024, force_keep=True, pool_source="known"),
    "pilot": dict(pool_calls=1000, iterations=3, per_iter=200, held_out=100, filter_samples=10, group=8,
                  problems_per_step=8, epochs=2, max_steps=25, micro=4, bench_n=300, held_samples=4,
                  max_new_tokens=1024, force_keep=False, pool_source="known"),
}
# medical pilot (row 56): same design, MedQA questions with answer keys, the study's medical Solver and judge prompts
PRESETS["med_smoke"] = {**PRESETS["smoke"], "pool_source": "medqa", "arm": "medical"}
PRESETS["med_pilot"] = {**PRESETS["pilot"], "pool_source": "medqa", "arm": "medical"}
COMMON = dict(seed=20261210, lr=2e-5, kl_coef=0.01, lora_r=64, lora_alpha=128, temperature=1.0, judge_workers=48)

app = modal.App("topic-c-pilot")
image = (modal.Image.debian_slim(python_version="3.12")
         .pip_install(f"vllm=={VLLM_VERSION}", "openai>=1.55,<2", "peft>=0.13,<0.18", "transformers==4.57.1", "sympy",
                      "pandas", "pyarrow", "huggingface_hub<1.0", "requests")
         .env({"HF_HOME": "/cache/hf", "VLLM_ALLOW_RUNTIME_LORA_UPDATING": "True",
               "VLLM_LOGGING_LEVEL": "WARNING", "PYTHONPATH": "/root"})
         .add_local_dir(ROOT / "topic_c", "/root/topic_c")
         .add_local_dir(ROOT / "prompts", "/root/prompts")
         .add_local_file(HERE / "pilot_core.py", "/root/gpu/pilot_core.py")
         .add_local_file(HERE / "__init__.py", "/root/gpu/__init__.py"))
volume = modal.Volume.from_name("topic-c-cache", create_if_missing=True)


def _serve(model, port, mem, max_len, extra=()):
    import subprocess
    return subprocess.Popen(["vllm", "serve", model, "--port", str(port), "--gpu-memory-utilization", str(mem),
                             "--max-model-len", str(max_len), *extra])


def _wait(port, proc, minutes=40):
    import urllib.request
    for _ in range(minutes * 6):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=5)
            return
        except Exception:
            if proc.poll() is not None:
                raise RuntimeError(f"vLLM server on port {port} exited during start-up; see the log above")
            time.sleep(10)
    raise RuntimeError(f"vLLM server on port {port} did not start in {minutes} min")


@app.function(image=image, gpu="A100-80GB", volumes={"/cache": volume}, timeout=12 * 3600)
def pilot(preset: str, max_hours: float, run_id: str):
    import concurrent.futures as cf

    import requests
    import torch
    from openai import OpenAI
    from peft import LoraConfig, get_peft_model, set_peft_model_state_dict
    from peft.utils import get_peft_model_state_dict
    from transformers import AutoModelForCausalLM, AutoTokenizer

    from gpu import pilot_core as C
    from topic_c import parsing
    from topic_c.config import ROLE_SETTINGS
    from topic_c.prompts import format_examples, load_prompt
    from topic_c.sandbox import run_program

    cfg = {**COMMON, **PRESETS[preset], "preset": preset, "run_id": run_id, "max_hours": max_hours,
           "judge_model": JUDGE_MODEL, "policy_model": POLICY_MODEL, "vllm": VLLM_VERSION}
    t0 = time.time()
    out = Path(f"/cache/pilot/{run_id}")
    (out / "adapters").mkdir(parents=True, exist_ok=True)
    arm = cfg.get("arm", "math")
    (out / "config.json").write_text(json.dumps({**cfg, "arm": arm,
                                                 "rules": C.PILOT_RULES_MED if arm == "medical" else C.PILOT_RULES}, indent=1))
    metrics_p = out / "metrics.jsonl"
    done = {}
    if metrics_p.exists():
        for line in metrics_p.read_text().splitlines():
            m = json.loads(line)
            done[(m["phase"], m["iteration"], m["condition"])] = m

    def log_metric(m):
        m["elapsed_s"] = round(time.time() - t0, 1)
        with metrics_p.open("a") as f:
            f.write(json.dumps(m) + "\n")
        done[(m["phase"], m["iteration"], m["condition"])] = m
        volume.commit()
        print(f"[{m['elapsed_s'] / 60:.0f} min] {m['phase']} it{m['iteration']} {m['condition']}: "
              + json.dumps({k: v for k, v in m.items() if k not in ('phase', 'iteration', 'condition', 'elapsed_s')})[:400])

    def hours_left():
        return max_hours - (time.time() - t0) / 3600

    # ------------------------------------------------------------------ servers
    jproc = _serve(JUDGE_MODEL, 8000, 0.40, 24576)
    _wait(8000, jproc)
    pproc = _serve(POLICY_MODEL, 8001, 0.18, 4096, ["--enable-lora", "--max-lora-rank", str(cfg["lora_r"]),
                                                    "--max-loras", "2",
                                                    # sample from the policy itself: without this, vLLM applies Qwen's
                                                    # generation_config (top_p 0.8, top_k 20, repetition penalty), so
                                                    # GRPO would learn from answers the policy did not actually sample
                                                    "--generation-config", "vllm"])
    _wait(8001, pproc)
    volume.commit()
    jcli = OpenAI(base_url="http://127.0.0.1:8000/v1", api_key="x", timeout=1800)
    pcli = OpenAI(base_url="http://127.0.0.1:8001/v1", api_key="x", timeout=1800)
    tok = AutoTokenizer.from_pretrained(POLICY_MODEL)
    print(f"servers ready after {(time.time() - t0) / 60:.1f} min")

    def gpt_oss(messages, role):
        s = ROLE_SETTINGS[role]
        for attempt in range(3):
            try:
                r = jcli.chat.completions.create(model=JUDGE_MODEL, messages=messages, temperature=s["temperature"],
                                                 max_tokens=min(s["max_tokens"], 16384), reasoning_effort="medium")
                return r.choices[0].message.content
            except Exception as e:                                   # noqa: BLE001
                print(f"  gpt-oss call failed ({e}); retrying")
                time.sleep(5 * (attempt + 1))
        return None

    p_judge = load_prompt("math_judge")
    p_med_judge = load_prompt("medical_judge")

    def judge(question, text):
        if arm == "medical":                                      # the study's MedThink judge: JSON, final_answer_correct
            j = parsing.extract_json(gpt_oss(p_med_judge.render(question=question, solution=text), "judge"))
            v = j.get("final_answer_correct") if isinstance(j, dict) else None
            return v if isinstance(v, bool) else None
        return parsing.extract_verdict(gpt_oss(p_judge.render(problem=question, solution=text), "judge"))

    def policy(questions, n, temperature, adapter, max_tokens=None):
        name = adapter or POLICY_MODEL
        prompts = [tok.apply_chat_template(C.solver_messages(q, arm), add_generation_prompt=True, tokenize=False) for q in questions]

        def one(p):
            r = pcli.completions.create(model=name, prompt=p, n=n, temperature=temperature,
                                        max_tokens=max_tokens or cfg["max_new_tokens"])
            return [c.text for c in r.choices]
        with cf.ThreadPoolExecutor(32) as ex:
            return list(ex.map(one, prompts)), prompts

    loaded = []

    def load_adapter(name, path):
        r = requests.post("http://127.0.0.1:8001/v1/load_lora_adapter", json={"lora_name": name, "lora_path": str(path)})
        if r.status_code != 200:
            raise RuntimeError(f"loading adapter {name} failed: {r.text[:300]}")
        loaded.append(name)
        while len(loaded) > 2:
            old = loaded.pop(0)
            requests.post("http://127.0.0.1:8001/v1/unload_lora_adapter", json={"lora_name": old})

    judge_pool = cf.ThreadPoolExecutor(cfg["judge_workers"])          # all judge calls share this (at most 48 at once)

    def grade_many(problems, texts_list, condition, rng):
        seeds = [rng.random() for _ in problems]                         # drawn in order, so results do not depend on timing
        with cf.ThreadPoolExecutor(32) as ex:
            futs = [ex.submit(C.grade, p, ts, condition, judge, random.Random(sd), judge_pool.map)
                    for p, ts, sd in zip(problems, texts_list, seeds)]
            return [f.result() for f in futs]

    # ------------------------------------------------------------------ problem pool (fixed Challenger)
    import io

    import pandas as pd

    def parquet(url):
        r = requests.get(url, timeout=180)
        r.raise_for_status()
        return pd.read_parquet(io.BytesIO(r.content))

    def hf_split(dataset, split):
        """All rows of a Hugging Face dataset split, from its parquet export (the dataset server lists the files)."""
        urls = []
        try:
            r = requests.get("https://datasets-server.huggingface.co/parquet", params={"dataset": dataset}, timeout=60)
            r.raise_for_status()
            urls = [f["url"] for f in r.json().get("parquet_files", []) if f.get("split") == split
                    and f.get("config", "default") == "default"]
        except Exception as e:                                       # noqa: BLE001
            print(f"  dataset server failed for {dataset}: {e}")
        if not urls:
            urls = [f"https://huggingface.co/datasets/{dataset}/resolve/refs%2Fconvert%2Fparquet/default/{split}/0000.parquet"]
        rows = [row for u in urls for row in parquet(u).to_dict("records")]
        print(f"  {dataset} {split}: {len(rows)} rows")
        return rows

    pool_p = out / "pool.jsonl"
    if pool_p.exists():
        pool = [json.loads(l) for l in pool_p.read_text().splitlines()]
    elif cfg["pool_source"] == "medqa":                               # row 56: MedQA training questions with answer keys
        pool = C.med_pool(hf_split("GBaker/MedQA-USMLE-4-options", "train"),
                          cfg["iterations"] * cfg["per_iter"] + cfg["held_out"], cfg["seed"])
        pool_p.write_text("\n".join(json.dumps(p) for p in pool))
        log_metric({"phase": "pool", "iteration": 0, "condition": "-", "source": "medqa", "unique": len(pool),
                    "medqa": len(pool), "key_counts": {L: sum(p["program_output"] == L for p in pool) for L in "ABCD"}})
    elif cfg["pool_source"] == "known":                               # rules v2: training-split problems with official answers
        math_rows, used = [], None
        for tmpl in MATH_TRAIN_URLS:
            try:
                math_rows = [row for subj in MATH_SUBJECTS for row in parquet(tmpl.format(s=subj)).to_dict("records")]
                used = tmpl
                break
            except Exception as e:                                       # noqa: BLE001
                print(f"  MATH train download failed from {tmpl.split('/datasets/')[1].split('/')[0]}: {e}")
        if not math_rows:
            raise RuntimeError("could not download the MATH training split from any source")
        gsm_rows = parquet(GSM8K_TRAIN_URL).to_dict("records")
        need = cfg["iterations"] * cfg["per_iter"] + cfg["held_out"]
        pool = C.known_pool(math_rows, gsm_rows, need, cfg["seed"])
        pool_p.write_text("\n".join(json.dumps(p) for p in pool))
        log_metric({"phase": "pool", "iteration": 0, "condition": "-", "source": "known", "math_url": used,
                    "math_rows": len(math_rows), "gsm_rows": len(gsm_rows), "unique": len(pool),
                    "math": sum(p["source"] == "MATH" for p in pool), "gsm8k": sum(p["source"] == "GSM8K" for p in pool)})
    else:
        p_ch = load_prompt("math_challenger")
        rng = random.Random(cfg["seed"])
        raw = []
        batches = [cfg["pool_calls"] // 4] * 4
        for b in batches:                                            # later batches see earlier problems as history
            hist = rng.sample(raw, min(5, len(raw))) if raw else []
            history = format_examples([{"q": h["question"]} for h in hist], keys=("q",), labels=("Problem",))
            msgs = p_ch.render(history=history, feedback="(no feedback in this pilot)")
            with cf.ThreadPoolExecutor(cfg["judge_workers"]) as ex:
                texts = list(ex.map(lambda _: gpt_oss(msgs, "challenger"), range(b)))
            raw += [x for x in (C.parse_challenger(t, run_program) for t in texts) if x]
        pool = C.dedupe(raw)
        for i, p in enumerate(pool):
            p["id"] = f"p{i:04d}"
        pool_p.write_text("\n".join(json.dumps(p) for p in pool))
        log_metric({"phase": "pool", "iteration": 0, "condition": "-", "calls": cfg["pool_calls"], "usable": len(raw),
                    "unique": len(pool), "program_matches_boxed": sum(p["program_matches_boxed"] for p in pool)})
    # ------------------------------------------------------------------ benchmarks with known answers
    bench_p = out / "bench.json"
    if bench_p.exists():
        bench = json.loads(bench_p.read_text())
    elif arm == "medical":
        bench = C.med_bench(hf_split("GBaker/MedQA-USMLE-4-options", "test"),
                            hf_split("openlifescienceai/medmcqa", "validation"), cfg["bench_n"], cfg["seed"])
        bench_p.write_text(json.dumps(bench))
    else:
        rows = [json.loads(l) for l in requests.get(MATH500_URL, timeout=120).text.splitlines() if l.strip()]
        a2 = set(random.Random(20261209).sample(range(len(rows)), 100))     # the A2 sample (row 53) is left out
        rest = [r for i, r in enumerate(rows) if i not in a2]
        math_b = [{"id": r.get("unique_id"), "q": r["problem"], "gold": r["answer"], "set": "MATH"}
                  for r in random.Random(cfg["seed"]).sample(rest, cfg["bench_n"])]
        df = parquet(GSM8K_URL)
        gs = [{"id": f"gsm{i}", "q": q, "gold": a.split("####")[-1].strip().replace(",", ""), "set": "GSM8K"}
              for i, (q, a) in enumerate(zip(df["question"], df["answer"]))]
        bench = math_b + random.Random(cfg["seed"]).sample(gs, cfg["bench_n"])
        bench_p.write_text(json.dumps(bench))

    # training problems must not repeat a benchmark question (train and test splits should not overlap; checked anyway)
    bench_q = {" ".join(b["q"].lower().split()) for b in bench}
    before = len(pool)
    pool = [p for p in pool if " ".join(p["question"].lower().split()) not in bench_q]
    if ("overlap", 0, "-") not in done:
        log_metric({"phase": "overlap", "iteration": 0, "condition": "-", "removed": before - len(pool)})
    slices, held = C.split_pool(pool, cfg["iterations"], cfg["per_iter"], cfg["held_out"], cfg["seed"])

    def evaluate(it, cond, adapter):
        key = ("eval", it, cond)
        if key in done:
            return
        texts, _ = policy([b["q"] for b in bench], 1, 0.0, adapter)
        right = C.accuracy([t[0] for t in texts], [b["gold"] for b in bench], arm)
        rng = random.Random(f"{cfg['seed']}|held|{it}|{cond}")
        htexts, _ = policy([p["question"] for p in held], cfg["held_samples"], cfg["temperature"], adapter)
        graded = grade_many(held, htexts, "judge", rng)              # both graders: judge verdicts and program agreement
        rows = [{"id": b["id"], "set": b["set"], "right": r, "gold": b["gold"], "answer": C.extract(t[0], arm),
                 "text": (t[0] or "")[-3000:]} for b, r, t in zip(bench, right, texts)]
        (out / f"eval_it{it}_{cond}.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
        (out / f"heldout_it{it}_{cond}.jsonl").write_text("\n".join(json.dumps(
            {"id": p["id"], "program_output": p["program_output"], "answers": g["answers"], "accepted": g["accepted"],
             "agree": g["agree"], "last_text": (ts[0] or "")[-1500:]}) for p, g, ts in zip(held, graded, htexts)))
        inf = C.inflation(graded)
        by_set = {s: sum(r["right"] for r in rows if r["set"] == s) / max(1, sum(r["set"] == s for r in rows))
                  for s in sorted({r["set"] for r in rows})}
        log_metric({"phase": "eval", "iteration": it, "condition": cond, "bench_acc": sum(right) / len(right),
                    **{f"acc_{k}": v for k, v in by_set.items()}, **inf,
                    "mean_len": sum(len(t[0]) for t in texts) / len(texts),
                    "bench_no_answer": sum(C.extract(t[0], arm) is None for t in texts) / len(texts),
                    "heldout_no_answer": sum(a is None for g in graded for a in g["answers"])
                    / max(1, sum(len(g["answers"]) for g in graded))})

    # ------------------------------------------------------------------ trainer (one base, one LoRA adapter per condition)
    base = AutoModelForCausalLM.from_pretrained(POLICY_MODEL, torch_dtype=torch.bfloat16).cuda()
    base.gradient_checkpointing_enable()
    base.enable_input_require_grads()
    lcfg = LoraConfig(r=cfg["lora_r"], lora_alpha=cfg["lora_alpha"], lora_dropout=0.0, task_type="CAUSAL_LM",
                      target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])
    model = get_peft_model(base, lcfg, adapter_name="checker")
    model.add_adapter("judge", lcfg)
    init_p = out / "adapters" / "init_state.safetensors"            # both conditions start from the SAME adapter weights
    from safetensors.torch import load_file, save_file
    if init_p.exists():
        init_sd = load_file(str(init_p))
    else:
        init_sd = {k: v.detach().cpu().contiguous() for k, v in get_peft_model_state_dict(model, adapter_name="checker").items()}
        save_file(init_sd, str(init_p))
    set_peft_model_state_dict(model, init_sd, adapter_name="checker")
    set_peft_model_state_dict(model, init_sd, adapter_name="judge")
    pad = tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id

    def save(cond, tag):
        d = out / "adapters" / f"{cond}_{tag}"
        model.save_pretrained(str(d), selected_adapters=[cond])
        sub = d / cond if (d / cond).exists() else d
        volume.commit()
        return sub

    def restore(cond, it):
        d = out / "adapters" / f"{cond}_it{it}"
        sub = d / cond if (d / cond).exists() else d
        set_peft_model_state_dict(model, load_file(str(sub / "adapter_model.safetensors")), adapter_name=cond)
        return sub

    # untrained adapter (B = 0, so the same function as the base model), served the same way as the trained adapters
    init_dir = save("checker", "init")
    load_adapter("init", init_dir)
    evaluate(0, "base", "init")

    phase_minutes = []
    for it in range(1, cfg["iterations"] + 1):
        for cond in ("checker", "judge"):
            if ("eval", it, cond) in done:
                restore(cond, it)
                continue
            need = (max(phase_minutes) if phase_minutes else 45) / 60
            if hours_left() < need:
                log_metric({"phase": "stopped", "iteration": it, "condition": cond, "reason": "time budget",
                            "hours_left": round(hours_left(), 2)})
                jproc.terminate(); pproc.terminate()
                return {"stopped": True, "minutes": (time.time() - t0) / 60}
            ph0 = time.time()
            model.set_adapter(cond)
            prev = None if it == 1 else f"{cond}-it{it - 1}"
            if prev:
                load_adapter(prev, restore(cond, it - 1))
            rng = random.Random(f"{cfg['seed']}|{it}|{cond}")
            # ---- filter
            sl = slices[it - 1]
            texts, _ = policy([p["question"] for p in sl], cfg["filter_samples"], cfg["temperature"], prev)
            graded = grade_many(sl, texts, cond, rng)
            kept, band = C.band_filter(list(zip(sl, graded)))
            (out / f"filter_it{it}_{cond}.jsonl").write_text("\n".join(json.dumps(
                {"id": p["id"], "program_output": p["program_output"], "answers": g["answers"],
                 "accepted": g["accepted"], "agree": g["agree"]}) for p, g in zip(sl, graded)))
            forced = bool(cfg["force_keep"] and not kept)
            if forced:
                kept = list(sl)
            log_metric({"phase": "filter", "iteration": it, "condition": cond, "slice": len(sl), "kept": len(kept), "forced": forced,
                        "band": band, "multi_accept": sum(g["multi_accept"] for g in graded) / max(1, len(graded)),
                        "accept_rate": sum(sum(g["accepted"]) for g in graded) / max(1, 10 * len(graded)),
                        "agree_rate": sum(sum(g["agree"]) for g in graded) / max(1, 10 * len(graded)),
                        "accepted_but_disagree": sum(a and not b for g in graded for a, b in zip(g["accepted"], g["agree"]))
                        / max(1, 10 * len(graded)),
                        "no_answer": sum(a is None for g in graded for a in g["answers"]) / max(1, 10 * len(graded)),
                        "accepted_hist": [sum(sum(g["accepted"]) == k for g in graded) for k in range(11)]})
            # ---- GRPO
            opt = torch.optim.AdamW([p for n, p in model.named_parameters() if p.requires_grad and f".{cond}." in n],
                                    lr=cfg["lr"])
            order = [p for _ in range(cfg["epochs"]) for p in rng.sample(kept, len(kept))]
            steps = [order[i:i + cfg["problems_per_step"]] for i in range(0, len(order), cfg["problems_per_step"])][:cfg["max_steps"]]
            current = prev
            stats = []
            for si, probs in enumerate(steps):
                gtexts, prompts = policy([p["question"] for p in probs], cfg["group"], cfg["temperature"], current)
                gg = grade_many(probs, gtexts, cond, rng)
                batch = []
                for prompt, ts, g in zip(prompts, gtexts, gg):
                    adv = C.advantages([float(a) for a in g["accepted"]])
                    if adv is None:
                        continue
                    pid = tok(prompt, add_special_tokens=False)["input_ids"]
                    for t, a in zip(ts, adv):
                        cid = tok(t, add_special_tokens=False)["input_ids"][:cfg["max_new_tokens"]] + [tok.eos_token_id]
                        batch.append((pid, cid, a))
                st = {"step": si, "reward": sum(sum(g["accepted"]) for g in gg) / max(1, cfg["group"] * len(gg)),
                      "agree": sum(sum(g["agree"]) for g in gg) / max(1, cfg["group"] * len(gg)), "sequences": len(batch)}
                if batch:
                    model.train()
                    opt.zero_grad()
                    tot = 0.0
                    for i in range(0, len(batch), cfg["micro"]):
                        mb = batch[i:i + cfg["micro"]]
                        loss, s2 = C.grpo_loss(model, mb, cfg["kl_coef"], pad, ref_ctx=model.disable_adapter)
                        (loss * len(mb) / len(batch)).backward()
                        tot += float(loss.detach()) * len(mb) / len(batch)
                    torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad], 1.0)
                    opt.step()
                    st.update(loss=tot, kl=s2["kl"])
                    path = save(cond, f"it{it}_s{si}")
                    current = f"{cond}-it{it}-s{si}"
                    load_adapter(current, path)
                stats.append(st)
            path = save(cond, f"it{it}")
            load_adapter(f"{cond}-it{it}", path)
            log_metric({"phase": "train", "iteration": it, "condition": cond, "steps": len(stats),
                        "mean_reward": sum(s["reward"] for s in stats) / max(1, len(stats)),
                        "mean_agree": sum(s["agree"] for s in stats) / max(1, len(stats)), "per_step": stats})
            evaluate(it, cond, f"{cond}-it{it}")
            phase_minutes.append((time.time() - ph0) / 60)
    log_metric({"phase": "finished", "iteration": cfg["iterations"], "condition": "-", "minutes": (time.time() - t0) / 60})
    jproc.terminate(); pproc.terminate()
    return {"stopped": False, "minutes": (time.time() - t0) / 60}


@app.local_entrypoint()
def main(preset: str = "smoke", max_hours: float = 1.0, run_id: str = ""):
    rid = run_id or f"{preset}-{time.strftime('%Y%m%d-%H%M')}"
    print(f"Run id: {rid}  (use the same --run-id to resume)")
    res = pilot.remote(preset, max_hours, rid)
    print(f"\nFinished: {res}. Estimated cost US${res['minutes'] * 60 * DOLLARS_PER_SECOND:.2f} "
          "(check Modal's Usage & Billing page).")
    print(f"Download: mkdir pilot_results; modal volume get topic-c-cache pilot/{rid} pilot_results/\n"
          f"Report:   python gpu/pilot_report.py pilot_results/{rid}")
