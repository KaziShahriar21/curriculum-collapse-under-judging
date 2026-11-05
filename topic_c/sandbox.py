"""
Safe runner for the Challenger's Python programs (the math checker, decision 6).

Two layers:
1. A static check of the program before it runs: only maths-related imports, and no
   file, network, system or reflection functions (open, exec, eval, __import__, os, ...).
   A program that fails the check is never run.
2. The program runs in a separate Python process in isolated mode (-I), in an empty
   temporary folder, with a stripped environment and a time limit. On Linux/macOS it
   also gets memory and CPU limits.

    from topic_c.sandbox import run_program
    res = run_program(code)          # -> SandboxResult(ok, output, error, seconds)
    res.output                       # last non-empty line the program printed

Limitation (stated in the paper): on Windows there is no memory limit and the
static check, not the operating system, is what blocks file and network access.
"""

from __future__ import annotations

import ast
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from typing import Optional

ALLOWED_IMPORTS = {
    "math", "cmath", "fractions", "decimal", "itertools", "functools", "collections",
    "statistics", "sympy", "numbers", "operator", "heapq", "bisect", "string", "re",
    "random",
}
BANNED_NAMES = {
    "open", "exec", "eval", "compile", "__import__", "input", "globals", "locals", "vars",
    "getattr", "setattr", "delattr", "breakpoint", "exit", "quit", "memoryview", "help",
}
DEFAULT_TIMEOUT = 15.0
MAX_OUTPUT = 20_000


@dataclass
class SandboxResult:
    ok: bool
    output: Optional[str]
    error: Optional[str]
    seconds: float


def check_program(code: str) -> Optional[str]:
    """Return None if the program may run, else the reason it may not."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return f"syntax error: {e.msg} (line {e.lineno})"
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] not in ALLOWED_IMPORTS:
                    return f"import not allowed: {a.name}"
        elif isinstance(node, ast.ImportFrom):
            if node.level or (node.module or "").split(".")[0] not in ALLOWED_IMPORTS:
                return f"import not allowed: {node.module}"
        elif isinstance(node, ast.Name) and node.id in BANNED_NAMES:
            return f"name not allowed: {node.id}"
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return f"attribute not allowed: {node.attr}"
    return None


def _limits():  # pragma: no cover - only on POSIX
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (1 << 30, 1 << 30))       # 1 GB memory
    resource.setrlimit(resource.RLIMIT_CPU, (30, 30))                 # 30 s CPU
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))     # 1 MB files


def run_program(code: Optional[str], timeout: float = DEFAULT_TIMEOUT) -> SandboxResult:
    t0 = time.monotonic()
    if not code or not code.strip():
        return SandboxResult(False, None, "no program", 0.0)
    reason = check_program(code)
    if reason:
        return SandboxResult(False, None, f"blocked: {reason}", 0.0)
    env = {"PYTHONHASHSEED": "0", "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    for k in ("SYSTEMROOT", "PATH", "TEMP", "TMP"):   # Windows needs SYSTEMROOT to start Python
        if k in os.environ:
            env[k] = os.environ[k]
    with tempfile.TemporaryDirectory() as tmp:
        kwargs = dict(cwd=tmp, env=env, capture_output=True, text=True,
                      encoding="utf-8", errors="replace", timeout=timeout)
        if os.name == "posix":
            kwargs["preexec_fn"] = _limits
        try:
            p = subprocess.run([sys.executable, "-I", "-c", code], **kwargs)
        except subprocess.TimeoutExpired:
            return SandboxResult(False, None, f"timeout after {timeout:.0f} s", round(time.monotonic() - t0, 3))
    secs = round(time.monotonic() - t0, 3)
    out = (p.stdout or "")[-MAX_OUTPUT:]
    lines = [l.strip() for l in out.splitlines() if l.strip()]
    if p.returncode != 0:
        err = (p.stderr or "").strip().splitlines()
        return SandboxResult(False, lines[-1] if lines else None,
                             f"exit {p.returncode}: {err[-1] if err else ''}"[:300], secs)
    if not lines:
        return SandboxResult(False, None, "printed nothing", secs)
    return SandboxResult(True, lines[-1], None, secs)
