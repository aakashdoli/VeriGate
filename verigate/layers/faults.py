"""Layer 8: network / environment fault simulation (tasks/<task>/test_faults.py).

Simulates operational faults: packet loss gaps, queuing stalls with burst flushes,
severely delayed out-of-order packets, and clock jitter / NTP rollbacks.
Tasks without a fault suite return status="skipped".
"""

from pathlib import Path

from verigate.layers.base import TASKS, LayerResult, run_pytest

LAYER, NAME = 8, "Fault simulation"
SEED = 0


def check(task: str, impl: Path, timeout: float = 120) -> LayerResult:
    if not (TASKS / task / "test_faults.py").exists():
        return LayerResult(LAYER, NAME, "skipped", f"no fault simulation for {task}")
    return run_pytest(
        LAYER, NAME, task, impl, "test_faults.py", timeout,
        extra_args=(f"--hypothesis-seed={SEED}", "--tb=short"),
    )
