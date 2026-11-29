"""Offline tests: no API key or network needed. Run: python -m pytest -q"""
import json, sys, types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from topic_c.calllog import LoggedLLM, read_log
from topic_c.prompts import load_prompt, PROMPT_DIR, format_examples
from topic_c import parsing


class _Err(Exception):
    def __init__(self, status):
        super().__init__(f"status {status}")
        self.status_code = status
        self.response = types.SimpleNamespace(status_code=status, headers={"retry-after": "0"})


class FakeClient:
    """Mimics client.chat.completions.create; fails with 429 `fail_first` times."""
    def __init__(self, reply="The answer is \\boxed{4}.", fail_first=0):
        self.calls, self.reply, self.fail_first = 0, reply, fail_first
        self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self.create))

    def create(self, model, messages, **kw):
        self.calls += 1
        if self.calls <= self.fail_first:
            raise _Err(429)
        msg = types.SimpleNamespace(content=self.reply, reasoning="thinking...")
        choice = types.SimpleNamespace(message=msg, finish_reason="stop", logprobs=None)
        usage = types.SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15)
        return types.SimpleNamespace(choices=[choice], model=model, id="resp-1",
                                     system_fingerprint="fp", usage=usage)


def _call(llm, i=0):
    return llm.call(messages=[{"role": "user", "content": "2+2?"}], model="openai/gpt-oss-20b",
                    arm="math", condition="judge", round=1, role="solver", item_id="q1",
                    sample_index=i, prompt_id="math_solver", prompt_version="v1",
                    temperature=1.0, max_tokens=256)


def test_logging_retry_cache_and_restart(tmp_path):
    fake = FakeClient(fail_first=2)
    llm = LoggedLLM("t1", log_dir=tmp_path, client=fake)
    rec = _call(llm)
    assert rec["error"] is None and rec["attempts"] == 3
    assert rec["response_text"].endswith("\\boxed{4}.") and rec["reasoning_text"] == "thinking..."
    for key in ("timestamp_utc", "arm", "condition", "round", "role", "model_requested",
                "settings", "messages", "usage", "latency_s", "record_id"):
        assert key in rec
    assert "GROQ_API_KEY" not in json.dumps(rec)
    # identical request -> cache, no new API call
    again = _call(llm)
    assert again["cache_hit"] and fake.calls == 3
    # a different sample index is a new call
    _call(llm, i=1)
    assert fake.calls == 4
    # simulate a crash: half-written line, then restart -> cache rebuilt from the log
    with open(tmp_path / "t1.jsonl", "a") as f:
        f.write('{"broken": ')
    fake2 = FakeClient()
    llm2 = LoggedLLM("t1", log_dir=tmp_path, client=fake2)
    assert _call(llm2)["cache_hit"] and fake2.calls == 0
    assert len(read_log(tmp_path / "t1.jsonl")) == 2


def test_non_retryable_error_is_logged(tmp_path):
    class Bad(FakeClient):
        def create(self, model, messages, **kw):
            raise _Err(400)
    llm = LoggedLLM("t2", log_dir=tmp_path, client=Bad())
    rec = _call(llm)
    assert rec["error"] and rec["attempts"] == 1
    assert read_log(tmp_path / "t2.jsonl")[0]["error"]


def test_bad_labels_rejected(tmp_path):
    llm = LoggedLLM("t3", log_dir=tmp_path, client=FakeClient())
    try:
        llm.call(messages=[], model="m", arm="maths", condition="judge", round=1, role="solver")
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_all_prompts_load_and_render():
    for path in sorted(PROMPT_DIR.glob("*.txt")):
        p = load_prompt(path.stem)
        v2 = ("math_solver", "medical_solver",                                  # visible working
              "writing_challenger_persuasive", "writing_challenger_explanation",  # A14 spread
              "math_challenger", "medical_challenger")                            # Challenger feedback
        expected = "v3" if path.stem == "math_challenger" else "v2" if path.stem in v2 else "v1"   # v3: no tools
        assert p.version == expected and "user" in p.sections, path.name
        msgs = p.render(**{n: f"<{n}>" for n in p.placeholders()})
        assert all("{{" not in m["content"] for m in msgs), path.name


def test_parsing():
    assert parsing.extract_boxed(r"so \boxed{\frac{1}{2}}") == r"\frac{1}{2}"
    assert parsing.extract_tag("<question>Q?</question><python>print(1)</python>", "python") == "print(1)"
    assert parsing.extract_verdict("blah [[CORRECT]]") is True
    assert parsing.extract_verdict("[[INCORRECT]]") is False
    assert parsing.extract_verdict("no verdict") is None
    assert parsing.extract_letter("1. ...\nAnswer: C") == "C"
    assert parsing.extract_score(" 4") == 4
    j = parsing.extract_json('text ```json\n{"final_answer_correct": true, "number_of_recalled_steps": 2}\n```')
    assert j["final_answer_correct"] is True
    assert format_examples([{"problem": "1+1", "answer": "2"}]).startswith("Example 1")


def test_env_file_reading(tmp_path):
    from topic_c.calllog import _read_env_file
    p = tmp_path / ".env"
    p.write_text('﻿# comment\nOTHER=1\nexport GROQ_API_KEY="gsk_abc"\n', encoding="utf-8")
    assert _read_env_file("GROQ_API_KEY", p) == "gsk_abc"
    p.write_text("GROQ_API_KEY=\n", encoding="utf-8")
    assert _read_env_file("GROQ_API_KEY", p) is None
    assert _read_env_file("GROQ_API_KEY", tmp_path / "missing") is None


def test_parsing_robustness():
    assert parsing.extract_letter("1. ...\n**Answer:** B") == "B"
    assert parsing.extract_letter("Answer: **C**") == "C"
    assert parsing.extract_letter("Final answer: (D)") == "D"
    assert parsing.extract_letter("<think>Answer: A</think>\nAnswer: E") == "E"
    assert parsing.extract_score("<think>between 2 and 3 on 1-5</think>\n4") == 4
    assert parsing.extract_verdict("<think>[[CORRECT]]?</think>\n[[INCORRECT]]") is False


def test_tpm_413_is_retried(tmp_path, monkeypatch):
    import topic_c.calllog as cl
    monkeypatch.setattr(cl.time, "sleep", lambda s: None)

    class TPM(FakeClient):
        def create(self, model, messages, **kw):
            self.calls += 1
            if self.calls == 1:
                e = _Err(413)
                e.args = ("Request too large ... on tokens per minute (TPM): Limit 8000",)
                e.response.headers = {}
                raise e
            return super().create(model, messages, **kw)
    llm = LoggedLLM("t413", log_dir=tmp_path, client=TPM())
    rec = _call(llm)
    assert rec["error"] is None and rec["attempts"] == 2


def test_solver_live_check_needs_visible_working():
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
    from check_prompts import PLAN
    v = PLAN["math_solver"][3]
    assert v("\\boxed{29}")[0] is False                              # answer only
    assert v("We check residues mod 7 ... " * 6 + "\\boxed{29}")[0] is True
    m = PLAN["medical_solver"][3]
    assert m("Answer: A")[0] is False
