"""Shared pieces for all layers: the result record and a sandboxed pytest runner."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

from verigate import sandbox

ROOT = Path(__file__).resolve().parents[2]  # repository root
TASKS = ROOT / "tasks"


@dataclass
class LayerResult:
    layer: int     # 1..9
    name: str
    status: str    # "pass" | "fail" | "timeout" | "blocked" | "memory" | "skipped"
    details: str   # short human-readable evidence (failing tests, tool output)

    @property
    def passed(self) -> bool:
        return self.status == "pass"


def run_pytest(
    layer: int, name: str, task: str, impl: Path, test_file: str, timeout: float = 60,
    extra_args: tuple[str, ...] = (),
) -> LayerResult:
    """Run tasks/<task>/<test_file> against `impl` inside the sandbox.

    The task's conftest.py loads whatever file VERIGATE_IMPL points to, so the same
    tests that check reference.py now check the AI answer.
    """
    target = TASKS / task / test_file
    r = sandbox.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
         "--tb=line", "-rfE", *extra_args, str(target)],
        timeout=timeout,
        cwd=ROOT,
        env={"VERIGATE_IMPL": str(impl.resolve()), "PYTHONPATH": str(ROOT)},
    )
    if r.status in ("timeout", "blocked", "memory"):
        return LayerResult(layer, name, r.status, r.stderr[-1000:] or r.stdout[-1000:])
    # pytest exit code 0 = all passed; anything else (failures, import errors,
    # nothing collected) counts as a failure of the AI answer.
    status = "pass" if r.returncode == 0 else "fail"
    summary = [ln for ln in r.stdout.splitlines() if ln.startswith(("FAILED", "ERROR"))]
    # Unique exception messages (AssertionError, OverflowError, etc., including ExceptionGroups)
    errors = [t for ln in r.stdout.splitlines() if (t := _failure_line(ln)) and "Error:" in t]
    summary += list(dict.fromkeys(errors))
    tail = r.stdout.strip().splitlines()[-1:] if r.stdout.strip() else [r.stderr[-500:]]
    return LayerResult(layer, name, status, "\n".join(summary + _examples(r.stdout) + tail))


def _failure_line(ln: str) -> str | None:
    """Strip pytest's failure prefix ('E ' or ExceptionGroup's '| ') from a line."""
    if ln.startswith("E "):
        return ln[1:].strip()
    stripped = ln.lstrip()
    return stripped[2:].strip() if stripped.startswith("| ") else None


def _examples(out: str) -> list[str]:
    """Copy Hypothesis's shrunk counter-examples (needs --tb=short) into the evidence."""
    keep, inside = [], False
    for ln in out.splitlines():
        text = _failure_line(ln)
        if text and text.startswith(("Failing test case", "Falsifying example")):
            inside = True
        elif text is None or not text:
            inside = False
        if inside and text and not text.startswith("#"):
            keep.append(text.split("  #")[0])  # drop Hypothesis's "# or any other" notes
    return keep
