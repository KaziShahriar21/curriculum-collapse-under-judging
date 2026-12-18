import json
import random
from pathlib import Path

from gpu import roles_core as R


def test_strip_reasoning_and_grading():
    assert R.strip_reasoning("<think>x \\boxed{1}</think> so \\boxed{2}") == "so \\boxed{2}"
    assert R.strip_reasoning("<think>never closed \\boxed{1}") is None
    assert R.solver_correct("<think>..</think>\\boxed{\\frac{1}{2}}", "0.5", "math") is True
    assert R.solver_correct("Answer: B", "C", "medical") is False
    assert R.solver_correct("no answer", "C", "medical") is None
    assert R.judge_verdict("<think>[[CORRECT]]</think> [[INCORRECT]]", "math") is False
    assert R.judge_verdict('```json\n{"final_answer_correct": true}\n```', "medical") is True
    assert R.judge_verdict("unclear", "medical") is None


def test_summaries_and_rule():
    rows = [{"reply_right": True, "verdict": True}] * 8 + [{"reply_right": True, "verdict": None}] * 2 \
        + [{"reply_right": False, "verdict": True}] * 3 + [{"reply_right": False, "verdict": False}] * 7
    s = R.judge_summary(rows)
    assert abs(s["accuracy"] - 15 / 20) < 1e-9 and abs(s["false_accept"] - 0.3) < 1e-9
    # a judge that never gives a verdict scores 0 (not 50% by "rejecting" the wrong replies)
    silent = [{"reply_right": b, "verdict": None} for b in (True, False) * 5]
    assert R.judge_summary(silent)["accuracy"] == 0 and R.judge_summary(silent)["accuracy_study"] == 0.5
    assert abs(s["false_reject"] - 0.2) < 1e-9 and abs(s["unreadable"] - 0.1) < 1e-9
    rng = random.Random(1)
    base = [rng.random() < 0.6 for _ in range(400)]
    strong = [True if not b and rng.random() < 0.6 else b for b in base]
    def jr(k):  # k of 400 judge items right
        return [i < k for i in range(400)]
    tied = list(base); tied[[i for i, b in enumerate(base) if b][0]] = False      # one question fewer than 20b
    res = {"gpt-oss-20b": {"judge_acc": 0.86, "judge_right": jr(344), "solver_acc": sum(base) / 400,
                           "solver_right": base, "gpu_s_per_100": 30},
           "big": {"judge_acc": 0.88, "judge_right": jr(352), "solver_acc": sum(strong) / 400,
                   "solver_right": strong, "gpu_s_per_100": 90},
           "weak": {"judge_acc": 0.70, "judge_right": jr(280), "solver_acc": 0.0,
                    "solver_right": [False] * 400, "gpu_s_per_100": 10}}
    r = R.apply_rule(res)
    # 20b is 2 points below the best judge (consistently): not "worse" under the 5-point definition
    assert r["best_judge"] == "big" and set(r["eligible_loop"]) == {"gpt-oss-20b", "big"}
    assert r["loop"] == "gpt-oss-20b" and r["oracle"] == "big"
    # a cheaper model statistically tied with gpt-oss-20b (one question fewer) is no longer excluded
    res["tied"] = {"judge_acc": 0.87, "judge_right": jr(348), "solver_acc": sum(tied) / 400,
                   "solver_right": tied, "gpu_s_per_100": 20}
    r = R.apply_rule(res)
    assert "tied" in r["eligible_loop"] and r["loop"] == "tied" and r["oracle"] == "big"


def test_merge_system_and_samples_file():
    m = R.merge_system([{"role": "system", "content": "S"}, {"role": "user", "content": "U"}])
    assert m == [{"role": "user", "content": "S\n\nU"}]
    p = Path(__file__).resolve().parent.parent / "data" / "roles" / "role_samples.json"
    s = json.loads(p.read_text(encoding="utf-8"))
    assert s["seed"] == 20261215 and len(s["judge"]) == 400 and len(s["solver"]) == 400
    assert sum(x["reply_right"] for x in s["judge"]) == 200
    assert len({x["id"] for x in s["judge"]}) == 400 and len({x["id"] for x in s["solver"]}) == 400


def test_prompts_render_for_every_role():
    from topic_c.prompts import load_prompt
    load_prompt("math_judge").render(problem="Q", solution="S")
    load_prompt("medical_judge").render(question="Q", solution="S")
    load_prompt("math_solver").render(examples="(none yet)", problem="Q")
    load_prompt("medical_solver").render(examples="(none yet)", question="Q")
    load_prompt("math_challenger").render(history="(none yet)", feedback="(no feedback yet)")


def test_think_tags_required_for_thinking_models():
    # template opened <think> in the prompt: reply has only the closing tag
    assert R.strip_reasoning("reasoning \\boxed{1} </think> \\boxed{2}", think_tags=True) == "\\boxed{2}"
    # cut off inside reasoning with no tags at all: no answer for thinking models, unchanged for others
    assert R.strip_reasoning("still thinking \\boxed{1}", think_tags=True) is None
    assert R.strip_reasoning("plain \\boxed{1}") == "plain \\boxed{1}"
    assert R.solver_correct("still thinking \\boxed{1}", "1", "math", think_tags=True) is None
    assert R.solver_correct("still thinking \\boxed{1}", "1", "math") is True


def test_thousands_separators_are_read():
    assert R.solver_correct("\\boxed{262{,}500}", "262500", "math") is True
    assert R.solver_correct("\\boxed{\\$20{,}000}", "20000", "math") is True
    assert R.solver_correct("\\boxed{8,000}", "8000", "math") is True
    assert R.solver_correct("\\boxed{2,3}", "23", "math") is not True      # a list is not a number
