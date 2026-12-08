"""Layer 4: BDD scenarios (tasks/<task>/scenarios.feature via pytest-bdd)."""

from pathlib import Path

from verigate.layers.base import LayerResult, run_pytest

LAYER, NAME = 4, "BDD scenarios"


def check(task: str, impl: Path, timeout: float = 60) -> LayerResult:
    return run_pytest(LAYER, NAME, task, impl, "test_scenarios.py", timeout)
