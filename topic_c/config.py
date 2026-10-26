"""
Model names and generation settings used across the study.

Model IDs are Groq's names; check them once at https://console.groq.com/docs/models
(the prompt check in scripts/check_prompts.py --live also confirms them: it records
the model name the API actually returned).

The settings below are PROPOSED defaults for Stage 0 tools. Final settings for the
loop are fixed after Stage 1 and recorded in the decision record; change them here
only with a decision-record entry.
"""

MODELS = {
    "loop": "openai/gpt-oss-20b",      # Challenger, Solver and loop judge (decision 2)
    "oracle": "openai/gpt-oss-120b",   # oracle (decision 2)
    # Independent second judge, different model family (decision 2). Groq shut down
    # qwen/qwen3-32b on 17 Jul 2026 (console.groq.com/docs/deprecations); qwen/qwen3.8-27b
    # is the Qwen model Groq lists as current. Being tested in the Stage 0 live check;
    # see decision record item 2.
    "second_judge": "qwen/qwen3.8-27b",
}

ROLE_SETTINGS = {
    # R-Zero samples the Challenger and Solver at temperature 1.0
    # raised from 8192 after the first live check returned an empty reply (likely the
    # reasoning used up the token limit; confirm with scripts/show_log.py)
    "challenger": {"temperature": 1.0, "max_tokens": 16384},
    "solver": {"temperature": 1.0, "max_tokens": 8192},
    # judges and the oracle: low temperature for stable verdicts
    # (MedThink-Bench uses 0.1 and max_tokens 4096 for its judge)
    "judge": {"temperature": 0.1, "max_tokens": 4096},
    "second_judge": {"temperature": 0.1, "max_tokens": 8192},  # Qwen thinks before answering
    "oracle": {"temperature": 0.1, "max_tokens": 8192},
    # run once per criterion to write the G-Eval evaluation steps
    "steps_generator": {"temperature": 0.0, "max_tokens": 2048},
}
