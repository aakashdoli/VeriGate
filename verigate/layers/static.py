"""Layer 1: static analysis without executing AI code (ruff + mypy).

Checks defect-focused lint rules (syntax errors, undefined/unused names,
bugbear pitfalls) and static type checks via mypy inside the sandbox.
"""

from __future__ import annotations

import sys
from pathlib import Path

from verigate import sandbox
from verigate.layers.base import LayerResult

LAYER, NAME = 1, "Static analysis"
RUFF_SELECT = "E9,F,B,E711,E722"


def check(task: str, impl: Path, timeout: float = 30) -> LayerResult:
    del task
    target = impl.resolve()
    prefix = f"{target.parent}/"
    ruff_bin = Path(sys.executable).parent / "ruff"

    r_ruff = sandbox.run(
        [
            str(ruff_bin),
            "check", "--isolated", "--no-cache",
            "--output-format=concise", f"--select={RUFF_SELECT}",
            str(target),
        ],
        timeout=timeout,
    )
    if r_ruff.status in ("timeout", "blocked", "memory"):
        return LayerResult(LAYER, NAME, r_ruff.status, r_ruff.stderr[-1000:] or r_ruff.stdout[-1000:])

    r_mypy = sandbox.run(
        [
            sys.executable, "-m", "mypy",
            "--no-incremental", "--hide-error-context", "--no-error-summary",
            "--check-untyped-defs", "--no-implicit-optional",
            "--warn-unreachable", "--disallow-incomplete-defs",
            str(target),
        ],
        timeout=timeout,
    )
    if r_mypy.status in ("timeout", "blocked", "memory"):
        return LayerResult(LAYER, NAME, r_mypy.status, r_mypy.stderr[-1000:] or r_mypy.stdout[-1000:])

    issues: list[str] = []
    if r_ruff.returncode != 0:
        out = r_ruff.stdout or r_ruff.stderr
        for ln in out.splitlines():
            line = ln.replace(prefix, "").strip()
            if line and not line.startswith("Found "):
                issues.append(f"[ruff] {line}")
    if r_mypy.returncode != 0:
        out = r_mypy.stdout or r_mypy.stderr
        for ln in out.splitlines():
            line = ln.replace(prefix, "").strip()
            if line:
                issues.append(f"[mypy] {line}")

    if not issues and r_ruff.returncode == 0 and r_mypy.returncode == 0:
        return LayerResult(LAYER, NAME, "pass", "ruff: clean; mypy: clean")
    return LayerResult(LAYER, NAME, "fail", "\n".join(issues))
