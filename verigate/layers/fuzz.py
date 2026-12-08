"""Layer 7: fuzzing with messy / extreme finite floats (tasks/<task>/test_fuzz.py).

Steps off the exact 1/64 grid used by layers 5-6 to hunt for unexpected crashes
(OverflowError, ZeroDivisionError), NaN/inf leaks, and scale/quantization bugs.
"""

from pathlib import Path

from verigate.layers.base import LayerResult, run_pytest

LAYER, NAME = 7, "Fuzzing"
SEED = 0


def check(task: str, impl: Path, timeout: float = 120) -> LayerResult:
    return run_pytest(
        LAYER, NAME, task, impl, "test_fuzz.py", timeout,
        extra_args=(f"--hypothesis-seed={SEED}", "--tb=short"),
    )
