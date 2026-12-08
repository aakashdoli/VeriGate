"""Layer 2: security checks without executing AI code (AST import audit, bandit, pip-audit).

Checks:
  1. Syntax + stdlib-only import gate via AST (prevents `bandit -q` from silently
     returning 0 on SyntaxError and catches hallucinated / third-party packages).
  2. Static security scan with `bandit` inside the sandbox.
  3. Dependency vulnerability audit with `pip-audit` (runs against a companion
     `<impl>.requirements.txt` if present, or any non-stdlib imports detected).
"""

from __future__ import annotations

import ast
import subprocess
import sys
import tempfile
from pathlib import Path

from verigate import sandbox
from verigate.layers.base import LayerResult

LAYER, NAME = 2, "Security"
ALLOWED_IMPORTS = sys.stdlib_module_names | {"__future__"}


def _non_stdlib_imports(tree: ast.AST) -> list[str]:
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top not in ALLOWED_IMPORTS:
                    found.add(top)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            top = node.module.split(".")[0]
            if top not in ALLOWED_IMPORTS:
                found.add(top)
    return sorted(found)


def _run_pip_audit(req_path: Path, timeout: float) -> list[str]:
    # pip_audit imports pip_api, which calls `pip --version` via subprocess (blocked
    # by sandbox.py's audit hook). It only reads text requirement specs and never runs AI code.
    p = subprocess.run(
        [
            sys.executable, "-m", "pip_audit",
            "--disable-pip", "--no-deps", "--progress-spinner=off",
            "-r", str(req_path),
        ],
        capture_output=True, text=True, timeout=timeout, check=False,
    )
    if p.returncode == 0:
        return []
    raw_lines = [ln.strip() for ln in (p.stdout + "\n" + p.stderr).splitlines() if ln.strip()]
    filtered = [
        ln for ln in raw_lines
        if not ln.startswith(("WARNING:pip_audit", "Traceback", "File \""))
    ]
    kept = filtered if filtered else raw_lines[-5:]
    return [f"[pip-audit] {ln}" for ln in kept[-10:]]


def check(task: str, impl: Path, timeout: float = 30) -> LayerResult:
    del task
    target = impl.resolve()
    source = target.read_text(errors="replace")
    try:
        tree = ast.parse(source, filename=target.name)
    except SyntaxError as exc:
        return LayerResult(LAYER, NAME, "fail", f"[syntax] {exc.msg} (line {exc.lineno})")

    issues: list[str] = []
    non_stdlib = _non_stdlib_imports(tree)
    for mod in non_stdlib:
        issues.append(f"[imports] non-stdlib import not allowed: {mod}")

    r_bandit = sandbox.run(
        [
            sys.executable, "-m", "bandit", "-q", "-f", "custom",
            "--msg-template", "{test_id} ({severity}): {msg} [line {line}]",
            str(target),
        ],
        timeout=timeout,
    )
    if r_bandit.status in ("timeout", "blocked", "memory"):
        return LayerResult(
            LAYER, NAME, r_bandit.status, r_bandit.stderr[-1000:] or r_bandit.stdout[-1000:]
        )
    if r_bandit.returncode != 0:
        out = r_bandit.stdout or r_bandit.stderr
        for ln in out.splitlines():
            line = ln.strip()
            if line:
                issues.append(f"[bandit] {line}")

    req_file = target.with_suffix(".requirements.txt")
    if req_file.exists():
        issues.extend(_run_pip_audit(req_file, timeout))
    else:
        with tempfile.TemporaryDirectory() as tmp:
            temp_req = Path(tmp, "requirements.txt")
            temp_req.write_text("\n".join(non_stdlib))
            issues.extend(_run_pip_audit(temp_req, timeout))

    if not issues:
        return LayerResult(LAYER, NAME, "pass", "bandit: clean; pip-audit: clean")
    return LayerResult(LAYER, NAME, "fail", "\n".join(issues))
