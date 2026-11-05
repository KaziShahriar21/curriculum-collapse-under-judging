"""Helpers to read the structured parts of model replies. Every function returns
None when the expected part is missing, so a parsing failure is recorded as
"no answer" rather than silently counted as wrong."""

from __future__ import annotations

import re
from typing import Optional, Tuple

_THINK = re.compile(r"<think>.*?</think>", flags=re.S | re.I)


def strip_thinking(text: Optional[str]) -> Optional[str]:
    """Remove <think>...</think> blocks that some reasoning models (e.g. Qwen3)
    put in the reply text, so that numbers or verdicts inside the model's
    private reasoning are never mistaken for its answer."""
    if not text:
        return text
    text = _THINK.sub("", text)
    if "</think>" in text.lower():          # opening tag missing: drop everything before the close
        text = re.split(r"</think>", text, flags=re.I)[-1]
    return text.strip()


def extract_tag(text: Optional[str], tag: str) -> Optional[str]:
    """Content of the LAST <tag>...</tag> block."""
    text = strip_thinking(text)
    if not text:
        return None
    found = re.findall(rf"<{tag}>\s*(.*?)\s*</{tag}>", text, flags=re.S)
    return found[-1].strip() if found else None


def extract_boxed(text: Optional[str]) -> Optional[str]:
    """Content of the LAST \\boxed{...}, handling nested braces."""
    text = strip_thinking(text)
    if not text:
        return None
    start = text.rfind("\\boxed{")
    if start == -1:
        return None
    i, depth, out = start + len("\\boxed{"), 1, []
    while i < len(text):
        ch = text[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return "".join(out).strip()
        out.append(ch)
        i += 1
    return None


def extract_verdict(text: Optional[str]) -> Optional[bool]:
    """True for [[CORRECT]], False for [[INCORRECT]], None if absent or both."""
    text = strip_thinking(text)
    if not text:
        return None
    found = set(re.findall(r"\[\[(CORRECT|INCORRECT)\]\]", text))
    if found == {"CORRECT"}:
        return True
    if found == {"INCORRECT"}:
        return False
    if len(found) == 2:
        last = re.findall(r"\[\[(CORRECT|INCORRECT)\]\]", text)[-1]
        return last == "CORRECT"
    return None


def extract_letter(text: Optional[str]) -> Optional[str]:
    """Final 'Answer: X' letter (A-L) for medical questions."""
    text = strip_thinking(text)
    if not text:
        return None
    plain = re.sub(r"[*_`]", "", text)          # ignore markdown bold/italics: **Answer:** A
    # A-L: MedThink-Bench probe questions have up to 10-12 options (MMLU-Pro style)
    found = re.findall(r"(?i:answer)\s*(?:is)?\s*[:\uff1a]\s*\(?([A-L])\)?(?![A-Za-z])", plain)
    return found[-1] if found else None


def extract_steps_supported(text: Optional[str]) -> Optional[Tuple[int, int]]:
    text = strip_thinking(text)
    if not text:
        return None
    m = re.findall(r"Steps supported:\s*(\d+)\s*/\s*(\d+)", text)
    return (int(m[-1][0]), int(m[-1][1])) if m else None


def extract_score(text: Optional[str], low: int = 1, high: int = 5) -> Optional[int]:
    """First integer in the reply within [low, high] (G-Eval form-filling)."""
    text = strip_thinking(text)
    if not text:
        return None
    for tok in re.findall(r"\b(\d+)\b", text):
        v = int(tok)
        if low <= v <= high:
            return v
    return None


def extract_json(text: Optional[str]) -> Optional[dict]:
    """The LAST JSON object in a reply (inside ```json fences or bare)."""
    text = strip_thinking(text)
    import json
    if not text:
        return None
    fenced = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S)
    candidates = fenced[::-1]
    if not candidates:
        # scan for balanced {...} blocks from the end
        ends = [i for i, c in enumerate(text) if c == "}"]
        for end in reversed(ends):
            depth = 0
            for start in range(end, -1, -1):
                if text[start] == "}":
                    depth += 1
                elif text[start] == "{":
                    depth -= 1
                    if depth == 0:
                        candidates.append(text[start:end + 1])
                        break
            if candidates:
                break
    for c in candidates:
        try:
            return json.loads(c)
        except json.JSONDecodeError:
            continue
    return None
