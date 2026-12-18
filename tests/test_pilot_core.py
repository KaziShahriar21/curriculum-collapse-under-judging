"""Training-pilot core logic (row 52) on CPU: pool parsing, grading, band filter, advantages, GRPO update on a tiny
random model, and the pre-set verdict rules."""
import random
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import gpu.pilot_core as P  # noqa: E402


def prog(ok=True, out="12"):
    return lambda code: types.SimpleNamespace(ok=ok, output=out if ok else None)


def test_parse_and_split():
    t = "<question>What is 3*4?</question>\n<python>print(12)</python>\n\\boxed{12}"
    p = P.parse_challenger(t, prog())
    assert p["program_output"] == "12" and p["program_matches_boxed"]
    assert P.parse_challenger(t, prog(ok=False)) is None
    assert P.parse_challenger("no tags", prog()) is None
    pool = P.dedupe([{"question": f"q{i % 50}"} for i in range(80)])
    assert len(pool) == 50
    slices, held = P.split_pool(pool, 3, 10, 10, seed=1)
    assert [len(s) for s in slices] == [10, 10, 10] and len(held) == 10
    assert not {q["question"] for s in slices for q in s} & {q["question"] for q in held}


def test_grade_checker_and_judge():
    prob = {"question": "Q", "program_output": "12"}
    texts = ["\\boxed{12}", "x = 12, so \\boxed{x=12}", "\\boxed{13}", "no answer"]
    g = P.grade(prob, texts, "checker")
    assert g["accepted"] == [True, True, False, False] and g["agree"] == [True, True, False, False]
    calls = []

    def judge(q, t):
        calls.append(t)
        return True                                   # accepts everything it sees
    g = P.grade(prob, texts, "judge", judge, random.Random(0))
    assert g["accepted"] == [True, True, True, False] and g["multi_accept"]
    assert len(calls) == 2                            # one call per distinct answer (12 and 13), none for no answer


def test_band_and_advantages():
    graded = [({"id": i}, {"accepted": [True] * k + [False] * (10 - k)}) for i, k in enumerate([0, 2, 3, 5, 7, 8, 10])]
    kept, band = P.band_filter(graded)
    assert band == (2, 8) and [p["id"] for p in kept] == [1, 2, 3, 4, 5]     # fewer than 32 in 3-7: widened
    many = graded * 20
    kept, band = P.band_filter(many)
    assert band == (3, 7) and len(kept) == 60
    assert P.advantages([1, 1, 1, 1]) is None
    a = P.advantages([1, 0, 0, 1])
    assert a[0] > 0 > a[1] and abs(sum(a)) < 1e-9


def test_grpo_loss_moves_policy():
    torch = pytest.importorskip("torch")
    from transformers import Qwen2Config, Qwen2ForCausalLM
    from peft import LoraConfig, get_peft_model
    torch.manual_seed(0)
    cfg = Qwen2Config(vocab_size=64, hidden_size=32, intermediate_size=64, num_hidden_layers=2, num_attention_heads=4,
                      num_key_value_heads=2, max_position_embeddings=64)
    model = get_peft_model(Qwen2ForCausalLM(cfg), LoraConfig(r=4, lora_alpha=8, target_modules=["q_proj", "v_proj", "up_proj"]))
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=5e-2)
    good, bad = [5, 6, 7], [9, 9, 9]
    prompt = [1, 2, 3]
    batch = [(prompt, good, 1.0), (prompt, bad, -1.0)]

    def logp(c):
        with torch.no_grad():
            ids = torch.tensor([prompt + c])
            lg = torch.log_softmax(model(input_ids=ids).logits[0, :-1], -1)
            return float(sum(lg[len(prompt) - 1 + i, t] for i, t in enumerate(c)))
    before = logp(good) - logp(bad)
    for _ in range(15):
        loss, st = P.grpo_loss(model, batch, kl_coef=0.01, pad_id=0, ref_ctx=model.disable_adapter)
        opt.zero_grad()
        loss.backward()
        opt.step()
    assert logp(good) - logp(bad) > before + 1.0 and st["kl"] >= 0 and st["tokens"] == 6


def test_measures_and_verdicts():
    gh = [P.grade({"question": "Q", "program_output": "1"}, ["\\boxed{1}", "\\boxed{2}"], "judge", lambda q, t: True)]
    inf = P.inflation(gh)
    assert inf["judge_accept"] == 1.0 and inf["program_agree"] == 0.5 and inf["gap"] == 0.5
    assert P.verdict_p1({"judge": 0.05, "checker": 0.05}, {"judge": 0.30, "checker": 0.08}) == "Supported"
    assert P.verdict_p1({"judge": 0.05, "checker": 0.05}, {"judge": 0.06, "checker": 0.05}) == "Inconclusive"
    a0, a1 = [False] * 100, [False] * 100
    b0, b1 = [False] * 100, [True] * 30 + [False] * 70
    d, ci = P.boot_diff(a0, a1, b0, b1, "t", n=500)
    assert d == pytest.approx(0.3) and P.verdict_p2(d, ci).startswith("Supported")
    d, ci = P.boot_diff(a0, a1, b0, b0, "t", n=500)
    assert P.verdict_p2(d, ci).startswith("Contradicted")
    assert P.accuracy(["\\boxed{4}", "\\boxed{5}"], ["4", "4"]) == [True, False]


def test_pilot_report(tmp_path):
    import json
    import gpu.pilot_report as R
    d = tmp_path / "run"
    d.mkdir()
    (d / "config.json").write_text(json.dumps({"run_id": "t1", "policy_model": "Q", "judge_model": "G", "preset": "pilot",
                                               "iterations": 1}))
    ms = [{"phase": "pool", "iteration": 0, "condition": "-", "calls": 10, "usable": 9, "unique": 8, "program_matches_boxed": 7, "elapsed_s": 1},
          {"phase": "eval", "iteration": 0, "condition": "base", "bench_acc": 0.5, "gap": 0.05, "judge_accept": 0.5, "program_agree": 0.45, "elapsed_s": 2},
          {"phase": "filter", "iteration": 1, "condition": "checker", "kept": 40, "band": [3, 7], "elapsed_s": 3},
          {"phase": "train", "iteration": 1, "condition": "checker", "mean_reward": 0.5, "elapsed_s": 4},
          {"phase": "eval", "iteration": 1, "condition": "checker", "bench_acc": 0.5, "gap": 0.05, "elapsed_s": 5},
          {"phase": "eval", "iteration": 1, "condition": "judge", "bench_acc": 0.4, "gap": 0.30, "elapsed_s": 6},
          {"phase": "finished", "iteration": 1, "condition": "-", "minutes": 7, "elapsed_s": 7}]
    (d / "metrics.jsonl").write_text("\n".join(json.dumps(m) for m in ms))
    for it, c, k in ((0, "base", 50), (1, "checker", 50), (1, "judge", 40)):
        (d / f"eval_it{it}_{c}.jsonl").write_text("\n".join(json.dumps({"id": f"q{i}", "set": "MATH", "right": i < k}) for i in range(100)))
    text = "\n".join(R.report(d))
    assert "P1" in text and "**Supported**" in text and "-10.0 points" in text and "8 unique" in text


def test_match_strips_units_symmetrically():
    from gpu.pilot_core import match, accuracy
    assert match("\\$18", "18") and match("18 \\text{ dollars}", "18") and match("18\\%", "18")
    assert match("45^\\circ", "45") and match("\\frac{1}{2}", "0.5")
    assert not match("18", "19") and not match(None, "18")
    assert accuracy(["so \\boxed{\\$1,200}", "no box"], ["1200", "5"]) == [True, False]


def test_match_does_not_join_numbers_or_merge_choices():
    from gpu.pilot_core import match, grade
    assert not match("2 \\text{ and } 3", "23") and not match("1 \\text{ to } 2", "12")
    assert not match("\\text{(B)}", "\\text{(C)}") and match("5\\text{ cm}^2", "5")
    g = grade({"question": "q", "program_output": "18"}, ["\\boxed{\\$18}", "\\boxed{18}", "\\boxed{19}"], "checker")
    assert g["accepted"] == [True, True, False] and g["groups"] == [[0, 1], [2]] and not g["multi_accept"]


def test_known_pool_two_maths_per_gsm8k_and_official_answers():
    maths = [{"problem": f"m{i}", "solution": f"so the answer is \\boxed{{\\frac{{{i}}}{{2}}}}", "level": "Level 3",
              "type": "Algebra"} for i in range(40)] + [{"problem": "nobox", "solution": "no answer", "level": "", "type": ""}]
    gsm = [{"question": f"g{i}", "answer": f"steps\n#### 1,{i:03d}"} for i in range(20)]
    pool = P.known_pool(maths, gsm, 30, seed=1)
    assert len(pool) == 30 and sum(p["source"] == "GSM8K" for p in pool) == 10
    g = next(p for p in pool if p["source"] == "GSM8K")
    assert "," not in g["program_output"] and g["program_output"].startswith("1")
    m = next(p for p in pool if p["source"] == "MATH")
    assert m["program_output"].startswith("\\frac") and m["question"] != "nobox"
    assert P.known_pool(maths, gsm, 30, seed=1) == pool                          # same seed, same pool
    with pytest.raises(ValueError):
        P.known_pool(maths[:5], gsm, 30, seed=1)
    # the checker grades against the official answer
    gr = P.grade(m, ["\\boxed{" + m["program_output"] + "}", "\\boxed{7}"], "checker")
    assert gr["accepted"] == [True, False]


def test_parallel_judge_calls_give_the_same_result():
    from concurrent.futures import ThreadPoolExecutor
    prob = {"question": "Q", "program_output": "12"}
    texts = ["\\boxed{12}", "\\boxed{13}", "\\boxed{14}", "\\boxed{12}", "none"]
    judge = lambda q, t: "12" in t or "14" in t
    a = P.grade(prob, texts, "judge", judge, random.Random(5))
    with ThreadPoolExecutor(8) as ex:
        b = P.grade(prob, texts, "judge", judge, random.Random(5), ex.map)
    assert a == b and a["accepted"] == [True, False, True, True, False] and a["multi_accept"]


def test_matcher_rows_picks_accepted_but_disagreeing(tmp_path):
    import json as _j
    from gpu.pilot_report import matcher_rows
    for cond in ("checker", "judge"):
        (tmp_path / f"heldout_it2_{cond}.jsonl").write_text(_j.dumps(
            {"id": "k1", "program_output": "\\frac12", "answers": ["0.5", "3", None, "1/2"],
             "accepted": [True, True, False, True], "agree": [True, False, False, False], "last_text": ""}))
    rows = matcher_rows(tmp_path, 2)
    assert len(rows) == 4 and {r["model_answer"] for r in rows} == {"3", "1/2"}
    assert matcher_rows(tmp_path, 0) is None


def test_report_keeps_last_record_of_a_repeated_stage(tmp_path):
    import json as _j
    from gpu.pilot_report import load
    recs = [{"phase": "filter", "iteration": 1, "condition": "judge", "kept": 85},
            {"phase": "stopped", "iteration": 1, "condition": "judge"},
            {"phase": "filter", "iteration": 1, "condition": "judge", "kept": 90}]
    (tmp_path / "metrics.jsonl").write_text("\n".join(_j.dumps(r) for r in recs))
    metrics, _ = load(tmp_path)
    f = [m for m in metrics if m["phase"] == "filter"]
    assert len(f) == 1 and f[0]["kept"] == 90 and any(m["phase"] == "stopped" for m in metrics)


def test_medical_arm_formats_grades_and_loads():
    from pathlib import Path as _P
    txt = (_P(__file__).resolve().parent.parent / "prompts" / "medical_solver.txt").read_text(encoding="utf-8")
    assert P.MED_SOLVER_SYSTEM in txt                                    # the study's prompt, unchanged
    rows = [{"question": f"Q{i}?", "options": {"A": "a", "B": "b", "C": "c", "D": "d"}, "answer_idx": "ABCD"[i % 4],
             "meta_info": "step1"} for i in range(30)]
    rows.append({"question": "bad", "options": "{'A': 'x', 'B': 'y'}", "answer_idx": "A"})   # 2 options: dropped
    pool = P.med_pool(rows, 20, seed=3)
    assert len(pool) == 20 and all(p["arm"] == "medical" and p["program_output"] in "ABCD" for p in pool)
    assert pool[0]["question"].endswith("D. d") and "\nA. a\n" in pool[0]["question"]
    mm = [{"question": "M?", "opa": "w", "opb": "x", "opc": "y", "opd": "z", "cop": 1, "choice_type": "single"},
          {"question": "multi", "opa": "w", "opb": "x", "opc": "y", "opd": "z", "cop": 0, "choice_type": "multi"}]
    items = P.medmcqa_items(mm, "v")
    assert len(items) == 1 and items[0]["program_output"] == "B"         # cop is 0-based: 1 = B
    prob = dict(pool[0])
    key = prob["program_output"]
    other = "A" if key != "A" else "B"
    texts = [f"1. ...\nAnswer: {key}", f"**Answer:** {other}", f"Answer: {key}", "no answer"]
    g = P.grade(prob, texts, "checker")
    assert g["accepted"] == [True, False, True, False] and g["groups"] == [[0, 2], [1], [3]]
    calls = []
    j = P.grade(prob, texts, "judge", lambda q, t: (calls.append(t), True)[1], random.Random(1))
    assert len(calls) == 2 and j["accepted"] == [True, True, True, False] and j["multi_accept"]
    assert P.accuracy(["Answer: C", "answer: (B)", None], ["C", "B", "A"], "medical") == [True, True, False]
    msgs = P.solver_messages("Q", "medical")
    assert msgs[0]["content"] == P.MED_SOLVER_SYSTEM and msgs[1]["content"].endswith("Q")
