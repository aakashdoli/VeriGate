"""The 9 verification layers, in the order VeriGate runs them.

`built` flips to True as each layer module is implemented; the dashboard reads this list.
"""
from pathlib import Path
from typing import Protocol

from verigate.layers.base import LayerResult

LAYERS = [
    {"id": 1, "name": "Static analysis", "tools": "ruff, mypy", "built": True},
    {"id": 2, "name": "Security", "tools": "bandit, pip-audit", "built": True},
    {"id": 3, "name": "Unit tests", "tools": "pytest", "built": True},
    {"id": 4, "name": "BDD scenarios", "tools": "pytest-bdd", "built": True},
    {"id": 5, "name": "Property-based tests", "tools": "Hypothesis", "built": True},
    {"id": 6, "name": "Differential testing", "tools": "vs reference.py", "built": True},
    {"id": 7, "name": "Fuzzing", "tools": "Hypothesis (random inputs)", "built": True},
    {"id": 8, "name": "Fault simulation", "tools": "loss / delay / reorder / clock jitter",
     "built": True},
    {"id": 9, "name": "Bounded formal checks", "tools": "CrossHair / Z3", "built": True},
]

from verigate.layers import (
    bdd,
    differential,
    faults,
    formal,
    fuzz,
    properties,
    security,
    static,
    unit,
)


class _Layer(Protocol):
    def check(self, task: str, impl: Path) -> LayerResult: ...


CHECKS: tuple[_Layer, ...] = (
    static, security, unit, bdd, properties, differential, fuzz, faults, formal,
)


def verify(task: str, impl: Path) -> list[LayerResult]:
    """Run all 9 verification layers (1..9) on `impl` and return every result.

    Runs all layers instead of stopping on the first failure so VeriGate always
    records whether Layer 3 (unit tests) passed alongside deeper checks.
    """
    return [mod.check(task, impl) for mod in CHECKS]
