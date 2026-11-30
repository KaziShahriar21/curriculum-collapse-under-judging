"""
Model names and generation settings used across the study.

Model names depend on the provider (topic_c/providers.py): DeepInfra is the study
provider; Groq is kept only for the pilot logs. MODELS below is the table for the
provider chosen in .env (LLM_PROVIDER, default deepinfra).

Settings are fixed in the decision record; change them here only with a decision-record entry.
"""

from . import providers as _providers

PROVIDER = _providers.active_name()
MODELS = dict(_providers.get(PROVIDER)["models"])
# "loop":         Challenger, Solver and loop judge (decision 2): gpt-oss-20b
# "oracle":       oracle (decision 2): gpt-oss-120b
# "second_judge": independent second judge, different model family (decision 2): Qwen3.8-27B.
#                 (Groq retired qwen3-32b on 17 Jul 2026; qwen3.8-27b replaced it, decision item 2.)

# gpt-oss models take a reasoning_effort setting. Providers may use different defaults,
# so it is set explicitly ("medium", OpenAI's and Groq's default) for every gpt-oss role.
# The Qwen second judge is left at its default (thinking on).
_GPT_OSS = {"reasoning_effort": "medium"}

ROLE_SETTINGS = {
    # R-Zero samples the Challenger and Solver at temperature 1.0.
    # Challenger raised from 8192 after the first live check returned an empty reply
    # (reasoning used up the token limit). 16384 is also DeepInfra's maximum.
    "challenger": {"temperature": 1.0, "max_tokens": 16384, **_GPT_OSS},
    # Solver and judge raised from 8192 / 4096 to 16384 (DeepInfra's maximum) after the first
    # DeepInfra pilots: about 19% of math Solver replies and 3 of 9 math judge replies were cut
    # off. Only tokens actually used are paid for.
    "solver": {"temperature": 1.0, "max_tokens": 16384, **_GPT_OSS},
    # judges and the oracle: low temperature for stable verdicts
    # (MedThink-Bench uses 0.1 and max_tokens 4096 for its judge)
    "judge": {"temperature": 0.1, "max_tokens": 16384, **_GPT_OSS},
    # Oracle and second judge raised from 8192 to 16384 on 30 Nov 2026 (decision record row 37/40):
    # in the first Stage 3 A2 run, 19 of 100 math oracle replies and 149 of 500 medical Qwen
    # replies were cut off at 8192, so they had no answer. The A2 pass marks (90% / 85%) are unchanged.
    "second_judge": {"temperature": 0.1, "max_tokens": 16384},  # Qwen thinks before answering
    "oracle": {"temperature": 0.1, "max_tokens": 16384, **_GPT_OSS},
    # run once per criterion to write the G-Eval evaluation steps
    "steps_generator": {"temperature": 0.0, "max_tokens": 2048, **_GPT_OSS},
}
