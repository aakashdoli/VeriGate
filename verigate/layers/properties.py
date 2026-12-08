"""Layer 5: property-based tests (tasks/<task>/test_properties.py with Hypothesis).

Hypothesis generates hundreds of random inputs per invariant and shrinks any failure
to a minimal counter-example. The seed is fixed so a run can be repeated exactly.
"""

from pathlib import Path

from verigate.layers.base import LayerResult, run_pytest

LAYER, NAME = 5, "Property-based tests"
SEED = 0


def check(task: str, impl: Path, timeout: float = 120) -> LayerResult:
    return run_pytest(
        LAYER, NAME, task, impl, "test_properties.py", timeout,
        extra_args=(f"--hypothesis-seed={SEED}", "--tb=short"),
    )
