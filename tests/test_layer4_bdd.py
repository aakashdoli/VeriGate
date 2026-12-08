"""Layer 4 must pass the reference and catch a bug that layer 3 misses."""

from pathlib import Path

from verigate.layers import bdd, unit
from verigate.layers.base import TASKS

BUGGY = Path(__file__).parent / "buggy" / "token_bucket"


def test_reference_passes() -> None:
    r = bdd.check("token_bucket", TASKS / "token_bucket" / "reference.py")
    assert r.passed, r.details


def test_double_counting_passes_unit_tests_but_fails_scenarios() -> None:
    impl = BUGGY / "l4_available_double_counts.py"
    assert unit.check("token_bucket", impl).passed  # layer 3 is fooled
    r = bdd.check("token_bucket", impl)
    assert r.status == "fail"
    assert "checking_the_balance_repeatedly" in r.details
