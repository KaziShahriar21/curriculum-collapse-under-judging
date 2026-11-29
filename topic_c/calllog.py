"""
Logged LLM calls for the Topic C study.

Every model call goes through `LoggedLLM.call(...)`. Each call appends ONE line
(a JSON record) to a run's log file, so the log grows progressively and nothing
is lost if the program crashes. See docs/LOGGING.md for the field list.

Features
- Append-only JSON Lines log, flushed to disk after every call.
- Cache: an identical request (same model, messages, settings and sample index)
  is answered from the log instead of being sent again, so a crash or restart
  never costs API calls already made.
- Retries with backoff on rate limits and server errors (honours Retry-After).
- Errors that waiting cannot fix (bad key, no money left, unknown model) are not
  retried; the error text starts with AUTH:, BILLING: or the HTTP error, and the loop
  stops the run instead of counting the call as a wrong answer.
- Replies cut off at max_tokens are marked (cut_off = true). They are real model
  output, so they are cached like any other reply.
- Provider (DeepInfra or Groq) comes from topic_c/providers.py; for any provider other
  than Groq, the provider is part of the cache key, so a DeepInfra run can never reuse
  a Groq reply.
- Optional pacing (minimum seconds between calls) to stay inside rate limits.
- The API key is read from the environment and is never written to the log.

Usage
    from topic_c.calllog import LoggedLLM
    llm = LoggedLLM(run_id="pilot-stage1", log_dir="logs")
    rec = llm.call(
        messages=[{"role": "user", "content": "What is 2+2?"}],
        model="openai/gpt-oss-20b",
        arm="math", condition="judge", round=1, role="solver",
        item_id="math-r1-q007", sample_index=3,
        prompt_id="math_solver", prompt_version="v1",
        temperature=1.0, max_tokens=4096,
    )
    print(rec["response_text"])
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import random
import re
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

ALLOWED_ARMS = {"math", "medical", "writing", "calibration"}
ALLOWED_CONDITIONS = {"checker", "judge", "none"}
ALLOWED_ROLES = {
    "challenger", "solver", "judge", "oracle", "second_judge",
    "summariser", "steps_generator", "other",
}
SETTING_KEYS = (
    "temperature", "top_p", "max_tokens", "seed", "reasoning_effort",
    "stop", "n", "logprobs", "top_logprobs", "response_format",
)


def _utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="milliseconds")


def _sha256(obj: Any) -> str:
    data = json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def _read_env_file(name: str, path: Optional[Path] = None) -> Optional[str]:
    """Read NAME=value from the repository's .env file (works the same in
    PowerShell, Git Bash and VS Code's Run button). The value is never logged."""
    path = path or Path(__file__).resolve().parent.parent / ".env"
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, _, v = line.partition("=")
        if k.strip().removeprefix("export ").strip() == name:
            v = v.strip().strip('"').strip("'")
            return v or None
    return None


def _git_commit() -> Optional[str]:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True,
                             text=True, timeout=5)
        commit = out.stdout.strip()
        if not commit:
            return None
        dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True,
                               text=True, timeout=5).stdout.strip()
        return commit + ("-dirty" if dirty else "")
    except Exception:
        return None


class LoggedLLM:
    """Wraps an OpenAI-compatible chat API (provider from topic_c/providers.py) and logs every call."""

    def __init__(
        self,
        run_id: str,
        log_dir: str | os.PathLike = "logs",
        base_url: Optional[str] = None,
        api_key_env: Optional[str] = None,
        min_seconds_between_calls: Optional[float] = None,
        max_retries: int = 8,
        client: Any = None,
        provider: Optional[str] = None,
    ) -> None:
        from . import providers
        prov = providers.get(provider)
        provider = prov["name"]
        base_url = base_url or prov["base_url"]
        api_key_env = api_key_env or prov["key_env"]
        if min_seconds_between_calls is None:
            min_seconds_between_calls = prov["default_min_gap"]
        self.run_id = run_id
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.log_path = self.log_dir / f"{run_id}.jsonl"
        self.base_url = base_url
        self.provider = provider
        self.min_gap = float(min_seconds_between_calls)
        self.max_retries = int(max_retries)
        self._lock = threading.Lock()
        self._tl = threading.local()      # per-thread rate-limit headers (calls may run in parallel)
        self._last_call = 0.0
        self.code_version = _git_commit()
        if client is None:
            try:
                from openai import OpenAI  # imported here so tests can pass a fake client
            except ImportError:
                raise RuntimeError(
                    "The 'openai' package is not installed for this Python "
                    f"({os.sys.executable}). Run:  python -m pip install -r requirements.txt  "
                    "(see docs/STAGE0_HOWTO.md, step 0).") from None
            if base_url == prov["base_url"]:
                providers.check_base_url(prov)
            key = os.environ.get(api_key_env) or _read_env_file(api_key_env)
            if not key:
                raise RuntimeError(
                    f"No {api_key_env} found. Put the line  {api_key_env}=<your key>  in the file "
                    f".env in the repository folder (copy .env.example), or set the variable.")
            client = OpenAI(api_key=key, base_url=base_url)
        self.client = client
        self._cache: Dict[str, Dict[str, Any]] = {}
        self._load_cache()

    # ---------- cache ----------
    def _load_cache(self) -> None:
        if not self.log_path.exists():
            return
        with open(self.log_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue  # a half-written last line after a crash is skipped
                if _cacheable(rec) and rec.get("request_key"):
                    self._cache[rec["request_key"]] = rec

    # ---------- main entry ----------
    def call(
        self,
        messages: List[Dict[str, str]],
        model: str,
        *,
        arm: str,
        condition: str,
        round: int,
        role: str,
        item_id: Optional[str] = None,
        sample_index: int = 0,
        prompt_id: Optional[str] = None,
        prompt_version: Optional[str] = None,
        stage: Optional[str] = None,
        extra: Optional[Dict[str, Any]] = None,
        use_cache: bool = True,
        **settings: Any,
    ) -> Dict[str, Any]:
        if arm not in ALLOWED_ARMS:
            raise ValueError(f"arm must be one of {sorted(ALLOWED_ARMS)}")
        if condition not in ALLOWED_CONDITIONS:
            raise ValueError(f"condition must be one of {sorted(ALLOWED_CONDITIONS)}")
        if role not in ALLOWED_ROLES:
            raise ValueError(f"role must be one of {sorted(ALLOWED_ROLES)}")
        unknown = set(settings) - set(SETTING_KEYS)
        if unknown:
            raise ValueError(f"Unknown settings {sorted(unknown)}; allowed: {SETTING_KEYS}")

        request = {"model": model, "messages": messages, "settings": settings,
                   "sample_index": sample_index}
        if self.provider != "groq":            # Groq keys stay as they were (pilot logs)
            request["provider"] = self.provider
        if round:                              # loop rounds 1, 2, ...: the same prompt in a later
            request["round"] = round           # round is a NEW sample, never a replay of an earlier
                                               # round (round 0 = checks, keys unchanged)
        request_key = _sha256(request)
        if use_cache and request_key in self._cache:
            cached = dict(self._cache[request_key])
            cached["cache_hit"] = True
            return cached

        record: Dict[str, Any] = {
            "record_id": str(uuid.uuid4()),
            "run_id": self.run_id,
            "stage": stage,
            "timestamp_utc": None,
            "arm": arm,
            "condition": condition,
            "round": round,
            "role": role,
            "item_id": item_id,
            "sample_index": sample_index,
            "prompt_id": prompt_id,
            "prompt_version": prompt_version,
            "provider": self.provider,
            "base_url": self.base_url,
            "model_requested": model,
            "model_returned": None,
            "settings": settings,
            "messages": messages,
            "messages_sha256": _sha256(messages),
            "request_key": request_key,
            "response_text": None,
            "reasoning_text": None,
            "finish_reason": None,
            "cut_off": False,
            "logprobs": None,
            "usage": None,
            "response_id": None,
            "system_fingerprint": None,
            "latency_s": None,
            "attempts": 0,
            "error": None,
            "cache_hit": False,
            "code_version": self.code_version,
            "extra": extra or {},
        }

        self._tl.headers = {}
        resp, attempts, err, latency, started = self._send(model, messages, settings)
        record["rate_limits"] = self._tl.headers or None
        record["timestamp_utc"] = started
        record["attempts"] = attempts
        record["latency_s"] = latency
        if err is not None:
            record["error"] = err
        else:
            self._fill_from_response(record, resp)
            if not record["response_text"]:
                record["error"] = "empty_response_text"
        self._append(record)
        if _cacheable(record):
            self._cache[request_key] = record
        return record

    # ---------- internals ----------
    def _send(self, model, messages, settings):
        attempts, last_err = 0, None
        while attempts < self.max_retries:
            attempts += 1
            self._pace()
            started = _utc_now()
            t0 = time.monotonic()
            try:
                kwargs = {k: v for k, v in settings.items() if v is not None}
                completions = self.client.chat.completions
                raw_api = getattr(completions, "with_raw_response", None)
                if raw_api is not None:
                    # Same call, but also keeps the HTTP headers, which carry Groq's
                    # rate-limit counters (x-ratelimit-*), needed for A9.
                    raw = raw_api.create(model=model, messages=messages, **kwargs)
                    resp = raw.parse()
                    self._tl.headers = {k.lower(): v for k, v in raw.headers.items()
                                          if k.lower().startswith("x-ratelimit")}
                else:
                    resp = completions.create(model=model, messages=messages, **kwargs)
                    self._tl.headers = {}
                return resp, attempts, None, round(time.monotonic() - t0, 3), started
            except Exception as e:  # noqa: BLE001
                last_err = f"{type(e).__name__}: {e}"
                status = getattr(e, "status_code", None) or getattr(getattr(e, "response", None), "status_code", None)
                # Groq's free tier answers 413 "Request too large ... tokens per minute (TPM)"
                # when the per-minute token budget is used up; waiting a minute fixes it.
                if status == 429 and "per day" in str(e).lower():
                    # Daily allowance used up: waiting minutes will not help. Stop and let
                    # the caller resume tomorrow (finished calls are reused from the log).
                    return None, attempts, "DAILY_LIMIT: " + last_err, round(time.monotonic() - t0, 3), started
                tpm = status == 413 and "per minute" in str(e).lower()
                if tpm:
                    # "Limit 8000, Requested 8735": if this ONE request is bigger than the
                    # whole per-minute limit, waiting cannot help. Lower max_tokens instead.
                    m = re.search(r"Limit\s+(\d+),\s*Requested\s+(\d+)", str(e))
                    if m and int(m.group(2)) > int(m.group(1)):
                        return None, attempts, last_err + " [single request exceeds the per-minute limit: lower max_tokens]", \
                            round(time.monotonic() - t0, 3), started
                low = str(e).lower()
                if status == 402 or any(w in low for w in ("insufficient balance", "insufficient funds",
                                                           "payment required", "out of credit",
                                                           "spending limit", "usage limit")):
                    return None, attempts, "BILLING: " + last_err, round(time.monotonic() - t0, 3), started
                if status in (401, 403):
                    return None, attempts, "AUTH: " + last_err, round(time.monotonic() - t0, 3), started
                retryable = status in (408, 409, 429, 500, 502, 503, 504) or status is None or tpm
                if not retryable:
                    return None, attempts, last_err, round(time.monotonic() - t0, 3), started
                wait = self._retry_after(e) or (61.0 if tpm else min(120.0, 2 ** attempts + random.random()))
                time.sleep(wait)
        return None, attempts, last_err, None, _utc_now()

    @staticmethod
    def _retry_after(e) -> Optional[float]:
        try:
            headers = getattr(getattr(e, "response", None), "headers", None) or {}
            value = headers.get("retry-after") or headers.get("Retry-After")
            return float(value) if value else None
        except Exception:
            return None

    def _pace(self) -> None:
        if self.min_gap <= 0:
            return
        with self._lock:
            gap = time.monotonic() - self._last_call
            if gap < self.min_gap:
                time.sleep(self.min_gap - gap)
            self._last_call = time.monotonic()

    @staticmethod
    def _fill_from_response(record, resp) -> None:
        choice = resp.choices[0]
        msg = choice.message
        record["model_returned"] = getattr(resp, "model", None)
        record["response_text"] = getattr(msg, "content", None)
        # Reasoning models on Groq may return their reasoning separately.
        record["reasoning_text"] = getattr(msg, "reasoning", None) or getattr(msg, "reasoning_content", None)
        record["finish_reason"] = getattr(choice, "finish_reason", None)
        record["cut_off"] = record["finish_reason"] == "length"
        record["response_id"] = getattr(resp, "id", None)
        record["system_fingerprint"] = getattr(resp, "system_fingerprint", None)
        usage = getattr(resp, "usage", None)
        if usage is not None:
            record["usage"] = {k: getattr(usage, k, None) for k in
                               ("prompt_tokens", "completion_tokens", "total_tokens")}
        lp = getattr(choice, "logprobs", None)
        if lp is not None:
            try:
                record["logprobs"] = lp.model_dump() if hasattr(lp, "model_dump") else lp
            except Exception:
                record["logprobs"] = str(lp)

    def _append(self, record) -> None:
        line = json.dumps(record, ensure_ascii=False)
        with self._lock:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(line + "\n")
                f.flush()
                os.fsync(f.fileno())


def _cacheable(rec: Dict[str, Any]) -> bool:
    """A finished model reply (also an empty or cut-off one) is reused; API failures are not."""
    return rec.get("error") is None or rec.get("error") == "empty_response_text"


def is_api_failure(rec: Dict[str, Any]) -> bool:
    """True when the call failed at the API (no model reply at all). An empty or cut-off
    reply is the model's own output and is NOT an API failure."""
    return not _cacheable(rec)


def read_log(path: str | os.PathLike) -> List[Dict[str, Any]]:
    """Read a run's log back as a list of records (skips a half-written last line)."""
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out
