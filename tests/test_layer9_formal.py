"""Layer 9 must pass the reference and catch bugs that layers 3 to 8 miss."""

from pathlib import Path

from verigate.layers import bdd, differential, faults, formal, fuzz, properties, unit
from verigate.layers.base import TASKS

BUGGY = Path(__file__).parent / "buggy" / "token_bucket"


def test_reference_passes() -> None:
    r = formal.check("token_bucket", TASKS / "token_bucket" / "reference.py")
    assert r.passed, r.details


def test_falsy_zero_passes_layers_3_to_8_but_fails_formal() -> None:
    impl = BUGGY / "l9_falsy_zero_timestamp.py"
    for layer in (unit, bdd, properties, differential, fuzz, faults):
        assert layer.check("token_bucket", impl).passed, layer.NAME
    r = formal.check("token_bucket", impl)
    assert r.status == "fail"
    assert (
        "check_drain_then_refill" in r.details
        or "check_backwards_then_forwards" in r.details
    )


def test_magic_float_branch_is_caught(tmp_path: Path) -> None:
    src = (TASKS / "token_bucket" / "reference.py").read_text()
    bad = tmp_path / "magic_float.py"
    bad.write_text(
        src.replace(
            '        if n <= 0:\n            raise ValueError("n must be > 0")',
            '        if n <= 0:\n            raise ValueError("n must be > 0")\n'
            '        if n == 0.3:\n            return False',
        )
    )
    r = formal.check("token_bucket", bad)
    assert r.status == "fail" and "check_real_float_allow" in r.details
