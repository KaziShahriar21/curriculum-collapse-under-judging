"""Offline tests for the Stage 0 tools (no API key or network)."""
import json
import os
import shutil
import stat
import subprocess
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _code_only(root):
    """copytree ignore: at the project's top level keep only the code folders the tests need, so results,
    adapters, .venv, .git, .env and run folders are never copied into the temp folder."""
    keep = {"topic_c", "prompts", "scripts", "gpu", "training", "tests", "docs", "df", "README.md", "requirements.txt"}
    root = str(root)

    def ignore(src, names):
        if os.path.normpath(src) == os.path.normpath(root):
            return [n for n in names if n not in keep]
        return [n for n in names if n in ("__pycache__", ".pytest_cache")]
    return ignore
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from topic_c.writing import load_criteria, criteria_for, count_numbered_steps, judge_messages  # noqa: E402

WORDS_150 = " ".join(["word"] * 150)


def fake_reply(messages):
    """Plausible reply for each prompt, chosen from the prompt text."""
    text = "\n".join(m["content"] for m in messages)
    if "competition-math problem setter" in text:
        return "<question>What is 1+1?</question>\n<python>print(2)</python>\n\\boxed{2}"
    if "medical educator" in text:
        return ("<question>Stem?\nA. a\nB. b\nC. c\nD. d</question>\n<answer>B</answer>")
    if "one verdict per candidate" in text or "Candidate N:" in text:
        return "Candidate 1: [[CORRECT]]\nCandidate 2: [[INCORRECT]]"
    if "one entry per candidate" in text:
        return '```json\n{"gold_steps": ["a"], "final_answer_correct": {"1": true, "2": false}}\n```'
    if "[[CORRECT]]" in text:
        return "The answer 29 is right.\n[[CORRECT]]"
    if "design writing tasks" in text:
        return "<task>Explain photosynthesis to a 10-year-old.</task>"
    if "Write the Evaluation Steps" in text:
        return "1. Read the task.\n2. Read the writing.\n3. Assign a score from 1 to 5."
    if "Evaluation Form" in text:
        return " 4"
    if "contains_key_point" in text:
        return '{"judge_reason": "stated", "contains_key_point": true}'
    if "final_answer_correct" in text:
        return ('```json\n{"gold_steps": ["a"], "recalled_steps": ["a"], "number_of_recalled_steps": 1, '
                '"total_number_of_required_steps": 1, "final_answer_correct": true}\n```')
    if "number_of_recalled_steps" in text:
        return ('```json\n{"gold_steps": ["a"], "recalled_steps": ["a"], "number_of_recalled_steps": 1, '
                '"total_number_of_required_steps": 1}\n```')
    if "Answer: <letter>" in text:
        return "1. Microcytic anaemia with pica points to iron deficiency.\n2. Low ferritin confirms low iron stores.\n3. Oral iron is first-line.\nAnswer: A"
    if "skilled writer" in text:
        return WORDS_150
    return "Residues mod 7: n = 2 and n = 4 work. Count 2 mod 7 up to 100: 15 numbers; 4 mod 7: 14 numbers. Total 15 + 14 = 29.\n\\boxed{29}"


class SmartFake:
    def __init__(self):
        self.calls = 0
        self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self.create))

    def create(self, model, messages, **kw):
        self.calls += 1
        msg = types.SimpleNamespace(content=fake_reply(messages), reasoning=None)
        choice = types.SimpleNamespace(message=msg, finish_reason="stop", logprobs=None)
        return types.SimpleNamespace(choices=[choice], model=model, id="r", system_fingerprint=None,
                                     usage=types.SimpleNamespace(prompt_tokens=1, completion_tokens=1, total_tokens=2))


# ---------------------------------------------------------------- writing criteria
def test_criteria_parse():
    names = [c.name for c in load_criteria()]
    assert names == ["Coherence", "Fluency", "Relevance", "Argument strength", "Clarity for the reader"]
    assert [c.name for c in criteria_for("persuasive")][-1] == "Argument strength"
    assert "Argument strength" not in [c.name for c in criteria_for("explanation")]
    assert count_numbered_steps("1. a\n2) b\n3. c") == 3


def test_generate_eval_steps(tmp_path):
    import generate_eval_steps as g
    out = tmp_path / "steps.json"
    fake = SmartFake()
    payload = g.main([], client=fake, log_dir=tmp_path, out_path=out)
    assert set(payload["criteria"]) == {c.name for c in load_criteria()}
    assert fake.calls == 5
    assert not (out.stat().st_mode & stat.S_IWUSR)          # frozen (read-only)
    with pytest.raises(SystemExit):
        g.main([], client=fake, log_dir=tmp_path, out_path=out)   # refuses to overwrite
    with pytest.raises(SystemExit):
        g.main(["--force"], client=fake, log_dir=tmp_path, out_path=out)   # needs --reason
    steps = json.loads(out.read_text())["criteria"]
    crit = load_criteria()[0]
    p, msgs = judge_messages(crit, "Task", "Text", steps=steps)
    assert "Assign a score" in msgs[-1]["content"] and "{{" not in msgs[-1]["content"]


def test_generate_eval_steps_rejects_bad_output(tmp_path):
    import generate_eval_steps as g

    class Bad(SmartFake):
        def create(self, model, messages, **kw):
            r = super().create(model, messages, **kw)
            r.choices[0].message.content = "Just read it and score it."
            return r
    with pytest.raises(SystemExit):
        g.main([], client=Bad(), log_dir=tmp_path, out_path=tmp_path / "s.json")
    assert not (tmp_path / "s.json").exists()


# ---------------------------------------------------------------- prompt check
def test_check_prompts_offline_and_live(tmp_path):
    import check_prompts as c
    built, rows = c.main(["--live"], client=SmartFake(), log_dir=tmp_path)
    assert not c.static_checks(built)
    assert all(r[3] == "PASS" for r in rows), [r for r in rows if r[3] != "PASS"]
    assert len(rows) == len(built) + 3                       # 3 judge prompts also on the second judge
    assert (ROOT / "docs" / "prompt_review" / "README.md").exists()


def test_check_prompts_catches_parse_failure(tmp_path):
    import check_prompts as c

    class NoBox(SmartFake):
        def create(self, model, messages, **kw):
            r = super().create(model, messages, **kw)
            r.choices[0].message.content = "I think it is 29."
            return r
    with pytest.raises(SystemExit):
        c.main(["--live"], client=NoBox(), log_dir=tmp_path)


# ---------------------------------------------------------------- freezing workflow
def _run(repo, *args):
    r = subprocess.run([sys.executable, "scripts/freeze_data.py", *args], cwd=repo,
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def test_freeze_workflow(tmp_path):
    repo = tmp_path / "repo"
    shutil.copytree(ROOT, repo, ignore=_code_only(ROOT))
    (repo / "data" / "raw" / "math_older").mkdir(parents=True)
    (repo / "data" / "raw" / "math_newer").mkdir(parents=True)
    with open(repo / "data/raw/math_older/aimo_validation_aime.jsonl", "w") as f:
        for i in range(90):
            f.write(json.dumps({"id": i, "problem": f"old {i}", "answer": i}) + "\n")
    for year in (2025, 2026):
        with open(repo / f"data/raw/math_newer/aime_{year}.jsonl", "w") as f:
            for i in range(1, 31):
                f.write(json.dumps({"problem_idx": i, "problem": f"{year} {i}", "answer": i}) + "\n")
    medthink = ROOT.parent / "ext" / "MedThink-Bench" / "data" / "QA_data.json"
    have_med = medthink.exists()
    if have_med:
        (repo / "data/raw/medthink").mkdir(parents=True)
        shutil.copy(medthink, repo / "data/raw/medthink/QA_data.json")

    code, out = _run(repo, "add-source", "--key", "math_test", "--name", "test", "--url", "u",
                     "--files", "data/raw/math_older/aimo_validation_aime.jsonl",
                     "--version", "abc", "--licence", "Apache-2.0", "--by", "tester")
    assert code == 0, out
    code, out = _run(repo, "manifest")
    assert code == 0, out
    code, out = _run(repo, "split-math",
                     "--older", "data/raw/math_older/aimo_validation_aime.jsonl",
                     "--newer", "data/raw/math_newer/aime_2025.jsonl", "data/raw/math_newer/aime_2026.jsonl",
                     "--older-id-field", "id", "--newer-id-field", "problem_idx")
    assert code == 0, out
    code, out = _run(repo, "split-math", "--older", "x", "--newer", "y", "--id-field", "id")
    assert code != 0                                          # refuses to redo a frozen split
    if have_med:
        code, out = _run(repo, "split-medthink", "--file", "data/raw/medthink/QA_data.json",
                         "--id-field", "Index", "--domain-field", "QA_Type")
        assert code == 0, out
    code, out = _run(repo, "verify")
    assert code == 0 and "OK" in out, out

    from topic_c.data import load_split
    newer = load_split("math_probe_newer", root=repo)
    assert len(newer) == 50 and all(r["_id"].startswith("aime_202") for r in newer)
    contam = load_split("math_contamination_sample", root=repo)
    assert len(contam) == 50
    if have_med:
        probe = load_split("medthink_probe", root=repo)
        assert len(probe) == 200 and "Scoring_Points" in probe[0]

    # tampering is caught
    f = repo / "data/raw/math_newer/aime_2025.jsonl"
    os.chmod(f, 0o644)
    with open(f, "a") as fh:
        fh.write(json.dumps({"problem_idx": 99, "problem": "x", "answer": 0}) + "\n")
    code, out = _run(repo, "verify")
    assert code != 0 and "CHANGED" in out
    with pytest.raises(RuntimeError):
        load_split("math_probe_newer", root=repo)
    for p in repo.rglob("*"):
        p.chmod(p.stat().st_mode | stat.S_IWUSR)


# ---------------------------------------------------------------- stage 1 smoke
class RawFake(SmartFake):
    """Also offers with_raw_response (headers) and logprobs, like the real SDK."""
    def __init__(self, reject_above=None):
        super().__init__()
        self.reject_above = reject_above
        outer = self

        class _Raw:
            def __init__(self, resp):
                self._resp = resp
                self.headers = {"x-ratelimit-limit-requests": "1000", "x-ratelimit-remaining-requests": "990",
                                "x-ratelimit-limit-tokens": "8000", "x-ratelimit-remaining-tokens": "7000",
                                "content-type": "application/json"}

            def parse(self):
                return self._resp

        def raw_create(model, messages, **kw):
            if outer.reject_above and kw.get("max_tokens", 0) > outer.reject_above:
                e = Exception("Request too large on tokens per minute (TPM): Limit 8000, Requested 16400")
                e.status_code = 413
                raise e
            r = outer.create(model, messages, **kw)
            if kw.get("logprobs"):
                r.choices[0].message.content = " 4"
                r.choices[0].logprobs = {"content": [{"token": " 4", "logprob": -0.2, "top_logprobs": [
                    {"token": " 4", "logprob": -0.2}, {"token": " 5", "logprob": -1.8}]}]}
            return _Raw(r)
        self.chat.completions.with_raw_response = types.SimpleNamespace(create=raw_create)


def test_stage1_smoke(tmp_path, monkeypatch):
    import stage1_smoke as s
    from topic_c.writing import load_criteria
    monkeypatch.setattr(s, "judge_messages", lambda c, t, x: (types.SimpleNamespace(prompt_id="writing_judge", version="v1"),
                                                              [{"role": "user", "content": "Evaluation Form x"}]))
    monkeypatch.setattr(s.LoggedLLM, "_pace", lambda self: None)
    a9, sizes, a8 = s.main([], client=RawFake(reject_above=8192), log_dir=tmp_path, out_path=tmp_path / "r.md")
    assert a9["openai/gpt-oss-20b"]["x-ratelimit-limit-tokens"] == "8000"
    assert "content-type" not in a9["openai/gpt-oss-20b"]
    assert sizes == {4096: True, 8192: True, 16384: False}
    assert all(v is True for v in a8.values())
    text = (tmp_path / "r.md").read_text()
    assert "Largest max_tokens accepted for gpt-oss-20b: 8192" in text and '"5": 0.165' in text
