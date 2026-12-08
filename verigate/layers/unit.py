"""Layer 3: the task's hand-written unit tests (tasks/<task>/test_unit.py).

This is the "normal" check most benchmarks stop at; every deeper layer is
measured against it.
"""

from pathlib import Path

from verigate.layers.base import LayerResult, run_pytest

LAYER, NAME = 3, "Unit tests"


def check(task: str, impl: Path, timeout: float = 60) -> LayerResult:
    return run_pytest(LAYER, NAME, task, impl, "test_unit.py", timeout)
