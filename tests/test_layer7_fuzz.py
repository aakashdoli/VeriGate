"""Layer 7 must pass the reference and catch a bug that layers 3 to 6 miss."""

from pathlib import Path

from verigate.layers import bdd, differential, fuzz, properties, unit
from verigate.layers.base import TASKS

BUGGY = Path(__file__).parent / "buggy" / "token_bucket"


def test_reference_passes() -> None:
    r = fuzz.check("token_bucket", TASKS / "token_bucket" / "reference.py")
    assert r.passed, r.details


def test_nanosecond_quantization_passes_layers_3_to_6_but_fails_fuzz() -> None:
    impl = BUGGY / "l7_nanosecond_ints.py"
    for layer in (unit, bdd, properties, differential):
        assert layer.check("token_bucket", impl).passed, layer.NAME
    r = fuzz.check("token_bucket", impl)
    assert r.status == "fail"
    assert "OverflowError" in r.details or "AssertionError" in r.details
    assert "Failing test case" in r.details or "Falsifying example" in r.details


def test_nan_leak_is_caught(tmp_path: Path) -> None:
    src = (TASKS / "token_bucket" / "reference.py").read_text()
    bad = tmp_path / "nan_leak.py"
    bad.write_text(
        src.replace(
            "        return self.tokens",
            "        return float('nan') if now < 0 else self.tokens",
        )
    )
    r = fuzz.check("token_bucket", bad)
    assert r.status == "fail"
