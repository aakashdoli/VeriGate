"""Layer 6: differential testing against the trusted reference.py.

Same random inputs to both implementations; any difference in output is a bug in
the AI answer. Seed fixed for reproducibility.
"""

from pathlib import Path

from verigate.layers.base import LayerResult, run_pytest

LAYER, NAME = 6, "Differential testing"
SEED = 0


def check(task: str, impl: Path, timeout: float = 120) -> LayerResult:
    return run_pytest(
        LAYER, NAME, task, impl, "test_differential.py", timeout,
        extra_args=(f"--hypothesis-seed={SEED}", "--tb=short"),
    )
