"""Layer 6 must pass the reference and catch a bug that layers 3, 4 and 5 miss."""

from pathlib import Path

from verigate.layers import bdd, differential, properties, unit
from verigate.layers.base import TASKS

BUGGY = Path(__file__).parent / "buggy" / "token_bucket"


def test_reference_passes() -> None:
    r = differential.check("token_bucket", TASKS / "token_bucket" / "reference.py")
    assert r.passed, r.details


def test_stingy_bucket_passes_layers_3_to_5_but_fails_differential() -> None:
    impl = BUGGY / "l6_reject_loses_refill.py"
    for layer in (unit, bdd, properties):
        assert layer.check("token_bucket", impl).passed, layer.NAME
    r = differential.check("token_bucket", impl)
    assert r.status == "fail"
    assert "test_matches_reference" in r.details


def test_wrong_exception_is_caught(tmp_path: Path) -> None:
    # Raises TypeError instead of ValueError for bad n: differential compares errors too.
    src = (TASKS / "token_bucket" / "reference.py").read_text()
    bad = tmp_path / "wrong_error.py"
    bad.write_text(src.replace('raise ValueError("n must be > 0")', 'raise TypeError("bad n")'))
    r = differential.check("token_bucket", bad)
    assert r.status == "fail" and "TypeError" in r.details
