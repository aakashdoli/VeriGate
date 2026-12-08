"""Layer 3 must pass the reference and fail known-bad code."""

from pathlib import Path

from verigate.layers import unit
from verigate.layers.base import TASKS

BUGGY = Path(__file__).parent / "buggy" / "token_bucket"


def test_reference_passes() -> None:
    r = unit.check("token_bucket", TASKS / "token_bucket" / "reference.py")
    assert r.passed, r.details


def test_never_refills_is_caught() -> None:
    r = unit.check("token_bucket", BUGGY / "l3_never_refills.py")
    assert r.status == "fail"
    assert "test_fractional_refill" in r.details  # evidence names the broken rule


def test_syntax_error_is_a_failure_not_a_crash(tmp_path: Path) -> None:
    bad = tmp_path / "bad.py"
    bad.write_text("class TokenBucket(:\n")
    assert unit.check("token_bucket", bad).status == "fail"


def test_hanging_code_times_out(tmp_path: Path) -> None:
    hang = tmp_path / "hang.py"
    hang.write_text("while True:\n    pass\n")  # hangs while being imported
    assert unit.check("token_bucket", hang, timeout=2).status == "timeout"
