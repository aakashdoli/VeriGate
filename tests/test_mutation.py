"""Tests for isolated mutation testing of task reference suites."""

from pathlib import Path

import pytest

from verigate import mutation
from verigate.layers.base import TASKS
from verigate.mutation import load_mutation, run_mutation


def test_token_bucket_reference_mutation_score(tmp_path: Path) -> None:
    ref_path = TASKS / "token_bucket" / "reference.py"
    before = ref_path.read_bytes()

    out_json = tmp_path / "tb.json"
    res = run_mutation("token_bucket", save_path=out_json)

    assert ref_path.read_bytes() == before
    assert res.killed == 24
    assert res.survived == 3
    assert res.total == 27
    assert round(res.score, 3) == round(24 / 27, 3)
    assert len(res.survivor_diffs) == 3
    assert all('raise ValueError("XX' in d for d in res.survivor_diffs)
    assert load_mutation(out_json) == res


def test_weak_test_suite_leaves_behavioral_survivors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake_tasks = tmp_path / "tasks"
    tiny = fake_tasks / "tiny"
    tiny.mkdir(parents=True)
    (tiny / "__init__.py").write_text("")
    (tiny / "reference.py").write_text(
        "def clamp_nonneg(x: int) -> int:\n    return x if x > 0 else 0\n"
    )
    (tiny / "test_unit.py").write_text(
        "from .reference import clamp_nonneg\n\n"
        "def test_positive() -> None:\n"
        "    assert clamp_nonneg(5) == 5\n"
    )

    monkeypatch.setattr(mutation, "TASKS", fake_tasks)
    res = run_mutation("tiny")

    assert res.total > 0
    assert res.survived > 0
    assert res.score < 1.0
    assert len(res.survivor_diffs) == res.survived
