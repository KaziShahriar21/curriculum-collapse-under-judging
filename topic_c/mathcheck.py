"""
Decide whether two math answers are the same (e.g. '\\frac{1}{2}', '0.5', '1/2').

Used by the checker condition (Solver answer vs the program's output), for grouping
Solver answers before judging (decision 28), and for oracle labels.

    from topic_c.mathcheck import same_answer, normalize
    same_answer(r"\\frac{3}{4}", "0.75")   # True
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Optional

_WRAPPERS = [r"\\text\{([^{}]*)\}", r"\\mathrm\{([^{}]*)\}", r"\\mathbf\{([^{}]*)\}", r"\\boxed\{([^{}]*)\}"]


def normalize(ans: Optional[str]) -> Optional[str]:
    """Light clean-up of a written answer. Returns None for an empty answer."""
    if ans is None:
        return None
    s = str(ans).strip().strip("$").strip()
    for w in _WRAPPERS:
        s = re.sub(w, r"\1", s)
    for t in (r"\left", r"\right", r"\!", r"\,", r"\;", r"\:", r"\displaystyle", "^\\circ", "^{\\circ}",
              "\\%", "%", "°"):
        s = s.replace(t, "")
    s = s.replace(r"\dfrac", r"\frac").replace(r"\tfrac", r"\frac")
    s = re.sub(r"\s+", "", s)
    s = s.rstrip(".")
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", s):      # 1,000,000 -> 1000000
        s = s.replace(",", "")
    s = re.sub(r"^[a-zA-Z]\s*=", "", s)                     # x=5 -> 5
    # A worked answer such as "72+18=90" or "T-S=7056-2086=4970": the final value is what is
    # meant (fixed 6 Dec 2026, decision record row 47; before, such answers never matched).
    if "=" in s:
        s = s.rsplit("=", 1)[1]
    return s or None


def _latex_to_sympy(s: str) -> str:
    prev = None
    while prev != s:                                         # innermost first
        prev = s
        s = re.sub(r"\\frac\{([^{}]*)\}\{([^{}]*)\}", r"((\1)/(\2))", s)
        s = re.sub(r"\\sqrt\[([^{}\]]*)\]\{([^{}]*)\}", r"((\2)**(1/(\1)))", s)
        s = re.sub(r"\\sqrt\{([^{}]*)\}", r"sqrt(\1)", s)
    s = re.sub(r"\\frac(\d)(\d)", r"((\1)/(\2))", s)         # \frac12
    s = re.sub(r"\\sqrt(\d+)", r"sqrt(\1)", s)
    s = (s.replace(r"\pi", "pi").replace(r"\cdot", "*").replace(r"\times", "*")
          .replace("^", "**").replace("{", "(").replace("}", ")").replace("\\", ""))
    s = re.sub(r"(\d)(pi|sqrt|\()", r"\1*\2", s)             # 2pi -> 2*pi, 3sqrt(2) -> 3*sqrt(2)
    s = re.sub(r"\)(\d|pi|sqrt|\()", r")*\1", s)
    return s


@lru_cache(maxsize=20000)
def _value(s: str):
    """A number for the answer if it has one, else None."""
    if re.fullmatch(r"-?\d+(\.\d+)?([eE]-?\d+)?", s):
        return float(s)
    expr_text = _latex_to_sympy(s)
    # sympify evaluates text as Python, and these answers come from a model: allow only
    # digits, arithmetic and a few known function names, nothing else.
    if not re.fullmatch(r"[0-9+\-*/().\s]*", re.sub(r"\b(sqrt|pi|exp|log|sin|cos|tan)\b", "", expr_text)):
        return None
    try:
        import sympy
        expr = sympy.sympify(expr_text, evaluate=True)
        if expr.free_symbols:
            return None
        v = complex(sympy.N(expr, 30))
        return v.real if abs(v.imag) < 1e-12 else None
    except Exception:
        return None


def same_answer(a: Optional[str], b: Optional[str], rel_tol: float = 1e-6) -> bool:
    na, nb = normalize(a), normalize(b)
    if na is None or nb is None:
        return False
    if na == nb:
        return True
    va, vb = _value(na), _value(nb)
    if va is not None and vb is not None:
        return abs(va - vb) <= rel_tol * max(1.0, abs(va), abs(vb))
    return na.lower() == nb.lower()


def group_answers(answers):
    """Group equivalent answers. Returns a list of groups, each a list of indexes.
    None (no answer) is never grouped; it gets no group."""
    groups = []
    for i, a in enumerate(answers):
        if normalize(a) is None:
            continue
        for g in groups:
            if same_answer(answers[g[0]], a):
                g.append(i)
                break
        else:
            groups.append([i])
    return groups
