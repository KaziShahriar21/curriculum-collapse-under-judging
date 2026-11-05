"""
Which API provider serves the models, and under which names.

All study data comes from ONE provider (decision record: provider switch, Nov 2026).
The study provider is DeepInfra. Groq is kept only so the Stage 0-2 pilot logs can still
be read and re-run if ever needed; Groq results are pilot data and never mixed with
DeepInfra results.

Choose the provider with LLM_PROVIDER in .env (default: deepinfra). The API key is read
from the variable named in `key_env` (in .env or the environment); it is never logged.

Prices are USD per million tokens (input, output), as listed by the provider on
6 Nov 2026. They are only used for cost estimates and reports; the bill on the provider's
dashboard is what counts.
"""

from __future__ import annotations

import os
from typing import Dict, Optional

PROVIDERS: Dict[str, dict] = {
    "deepinfra": {
        "base_url": "https://api.deepinfra.com/v1/openai",
        "key_env": "LLM_API_KEY",
        "models": {
            "loop": "openai/gpt-oss-20b",
            "oracle": "openai/gpt-oss-120b",      # NOT openai/gpt-oss-120b-Ultra
            "second_judge": "Qwen/Qwen3.8-27B",   # NOT Qwen3.8-Flash / Qwen3.8-Max
        },
        "prices": {
            "openai/gpt-oss-20b": (0.03, 0.14),
            "openai/gpt-oss-120b": (0.037, 0.17),
            "Qwen/Qwen3.8-27B": (0.15, 1.875),    # 25% promo price; list price 0.20 / 2.50
        },
        "max_tokens_cap": 16384,                  # DeepInfra's cap for most models
        "default_min_gap": 0.0,                   # no per-minute token limit (200 parallel requests)
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "key_env": "GROQ_API_KEY",
        "models": {
            "loop": "openai/gpt-oss-20b",
            "oracle": "openai/gpt-oss-120b",
            "second_judge": "qwen/qwen3.8-27b",
        },
        "prices": {
            "openai/gpt-oss-20b": (0.075, 0.30),
            "openai/gpt-oss-120b": (0.15, 0.60),
            "qwen/qwen3.8-27b": (0.80, 4.00),
        },
        "max_tokens_cap": None,
        "default_min_gap": 2.0,                   # free-tier rate limits
    },
}

DEFAULT_PROVIDER = "deepinfra"


def active_name() -> str:
    """Provider chosen in the environment or .env (LLM_PROVIDER), else the study default."""
    from .calllog import _read_env_file
    name = (os.environ.get("LLM_PROVIDER") or _read_env_file("LLM_PROVIDER") or DEFAULT_PROVIDER).strip().lower()
    if name not in PROVIDERS:
        raise RuntimeError(f"LLM_PROVIDER={name!r} is not known; use one of {sorted(PROVIDERS)}.")
    return name


def get(name: Optional[str] = None) -> dict:
    name = name or active_name()
    if name not in PROVIDERS:
        raise RuntimeError(f"Unknown provider {name!r}; use one of {sorted(PROVIDERS)}.")
    p = dict(PROVIDERS[name])
    p["name"] = name
    return p


def check_base_url(provider: dict) -> None:
    """If .env also sets LLM_BASE_URL, it must agree with the provider table (no silent mix-ups)."""
    from .calllog import _read_env_file
    url = os.environ.get("LLM_BASE_URL") or _read_env_file("LLM_BASE_URL")
    if url and url.rstrip("/") != provider["base_url"].rstrip("/"):
        raise RuntimeError(f"LLM_BASE_URL in .env ({url}) does not match provider "
                           f"{provider['name']} ({provider['base_url']}). Fix .env.")


def run_name(base: str, provider: Optional[str] = None) -> str:
    """Log/run name for a non-Groq provider gets the provider as a suffix, so new runs never
    share a log file (or a cache) with the Groq pilot runs."""
    provider = provider or active_name()
    return base if provider == "groq" else f"{base}-{provider}"


def cost(model: str, prompt_tokens: int, completion_tokens: int, provider: Optional[str] = None) -> Optional[float]:
    prices = get(provider)["prices"].get(model)
    if not prices:
        return None
    return (prompt_tokens * prices[0] + completion_tokens * prices[1]) / 1_000_000
