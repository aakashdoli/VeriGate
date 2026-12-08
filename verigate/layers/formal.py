"""Layer 9: bounded formal checks using CrossHair + Z3 (tasks/<task>/formal.py).

Symbolically executes the implementation's branches using Z3-backed variables up
to a bounded step horizon, catching narrow conditional bugs ("needles in a
haystack") that random concrete sampling almost never hits.
"""

from __future__ import annotations

import sys
from pathlib import Path

from verigate import sandbox
from verigate.layers.base import ROOT, TASKS, LayerResult

LAYER, NAME = 9, "Bounded formal checks"


def check(task: str, impl: Path, timeout: float = 120) -> LayerResult:
    target = TASKS / task / "formal.py"
    r = sandbox.run(
        [
            sys.executable, "-m", "crosshair", "check",
            "--max_uninteresting_iterations=25",
            "--per_condition_timeout=5",
            str(target),
        ],
        timeout=timeout,
        cwd=ROOT,
        env={"VERIGATE_IMPL": str(impl.resolve()), "PYTHONPATH": str(ROOT)},
    )
    if r.status in ("timeout", "blocked", "memory"):
        return LayerResult(LAYER, NAME, r.status, r.stderr[-1000:] or r.stdout[-1000:])
    status = "pass" if r.returncode == 0 else "fail"
    out = r.stdout.strip().replace(f"{ROOT}/", "")
    details = out if out else r.stderr.strip()[-500:]
    return LayerResult(LAYER, NAME, status, details)
