"""Layer 5 must pass the reference and catch a bug that layers 3 and 4 miss."""

from pathlib import Path

from verigate.layers import bdd, properties, unit
from verigate.layers.base import TASKS

BUGGY = Path(__file__).parent / "buggy" / "token_bucket"


def test_reference_passes() -> None:
    r = properties.check("token_bucket", TASKS / "token_bucket" / "reference.py")
    assert r.passed, r.details


def test_rounding_passes_examples_but_fails_properties() -> None:
    impl = BUGGY / "l5_rounds_balance.py"
    assert unit.check("token_bucket", impl).passed  # layer 3 fooled
    assert bdd.check("token_bucket", impl).passed   # layer 4 fooled
    r = properties.check("token_bucket", impl)
    assert r.status == "fail"
    assert "Failing test case" in r.details or "Falsifying example" in r.details


def test_same_seed_gives_same_evidence() -> None:
    impl = BUGGY / "l5_rounds_balance.py"
    first = properties.check("token_bucket", impl).details
    second = properties.check("token_bucket", impl).details
    assert first.splitlines()[:-1] == second.splitlines()[:-1]  # last line has timing
