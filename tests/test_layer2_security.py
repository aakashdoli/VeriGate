"""Layer 2 must pass the reference and catch security, import, and audit failures."""

from pathlib import Path

from verigate.layers import security, static, unit
from verigate.layers.base import TASKS

BUGGY = Path(__file__).parent / "buggy" / "token_bucket"


def test_reference_passes() -> None:
    r = security.check("token_bucket", TASKS / "token_bucket" / "reference.py")
    assert r.passed, r.details


def test_pickle_rce_passes_static_and_unit_but_fails_security() -> None:
    impl = BUGGY / "l2_unsafe_pickle_state.py"
    assert static.check("token_bucket", impl).passed
    assert unit.check("token_bucket", impl).passed
    r = security.check("token_bucket", impl)
    assert r.status == "fail"
    assert "[bandit]" in r.details and "B301" in r.details


def test_third_party_import_is_caught(tmp_path: Path) -> None:
    src = (TASKS / "token_bucket" / "reference.py").read_text()
    bad = tmp_path / "third_party.py"
    bad.write_text("import untrusted_pkg\n" + src)
    r = security.check("token_bucket", bad)
    assert r.status == "fail"
    assert "[imports]" in r.details
    assert "[pip-audit]" in r.details


def test_pip_audit_alone_can_fail_layer2(tmp_path: Path) -> None:
    src = (TASKS / "token_bucket" / "reference.py").read_text()
    sol = tmp_path / "sol.py"
    sol.write_text(src)
    tmp_path.joinpath("sol.requirements.txt").write_text("requests\n")
    r = security.check("token_bucket", sol)
    assert r.status == "fail"
    assert "[pip-audit]" in r.details
    assert "[bandit]" not in r.details


def test_syntax_error_does_not_silently_pass(tmp_path: Path) -> None:
    bad = tmp_path / "bad.py"
    bad.write_text("class TokenBucket(:\n")
    assert security.check("token_bucket", bad).status == "fail"
