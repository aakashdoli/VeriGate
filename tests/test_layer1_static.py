"""Layer 1 must pass the reference and catch lint/type defects cleanly."""

from pathlib import Path

from verigate.layers import static, unit
from verigate.layers.base import TASKS

BUGGY = Path(__file__).parent / "buggy" / "token_bucket"


def test_reference_passes() -> None:
    r = static.check("token_bucket", TASKS / "token_bucket" / "reference.py")
    assert r.passed, r.details


def test_latent_fallback_bug_passes_unit_tests_but_fails_static() -> None:
    impl = BUGGY / "l1_dead_fallback_and_bad_type.py"
    assert unit.check("token_bucket", impl).passed
    r = static.check("token_bucket", impl)
    assert r.status == "fail"
    assert "F821" in r.details
    assert "Incompatible default" in r.details


def test_ruff_alone_can_fail_layer1(tmp_path: Path) -> None:
    src = (TASKS / "token_bucket" / "reference.py").read_text()
    bad = tmp_path / "ruff_only.py"
    bad.write_text(
        src.replace(
            "        elapsed = max(0.0, now - self.last)",
            "        dead_var = 1\n        elapsed = max(0.0, now - self.last)",
        )
    )
    r = static.check("token_bucket", bad)
    assert r.status == "fail"
    assert "[ruff]" in r.details and "F841" in r.details
    assert "[mypy]" not in r.details


def test_mypy_alone_can_fail_layer1(tmp_path: Path) -> None:
    src = (TASKS / "token_bucket" / "reference.py").read_text()
    bad = tmp_path / "mypy_only.py"
    bad.write_text(src.replace("return True", "return 1"))
    r = static.check("token_bucket", bad)
    assert r.status == "fail"
    assert "[mypy]" in r.details and "Incompatible return value type" in r.details
    assert "[ruff]" not in r.details
