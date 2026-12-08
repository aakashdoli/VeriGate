"""End-to-end tests for the 9-layer runner and reporting module."""

from pathlib import Path

from verigate.layers.base import TASKS, LayerResult
from verigate.report import (
    SampleReport,
    evaluate_file,
    format_summary_table,
    load_report,
    save_report,
    summarize,
)

BUGGY = Path(__file__).parent / "buggy" / "token_bucket"


def _make_layers(
    fail: set[int] | None = None,
    skip: set[int] | None = None,
) -> list[LayerResult]:
    fail = fail or set()
    skip = skip or set()
    return [
        LayerResult(
            i,
            f"Layer {i}",
            "fail" if i in fail else ("skipped" if i in skip else "pass"),
            "failed" if i in fail else "ok",
        )
        for i in range(1, 10)
    ]


def test_evaluate_reference_passes_all_9_layers() -> None:
    rep = evaluate_file(
        "token_bucket", TASKS / "token_bucket" / "reference.py", model="reference"
    )
    assert [r.layer for r in rep.layers] == list(range(1, 10))
    assert rep.passed_unit
    assert rep.passed_all
    assert rep.first_failing_layer is None
    assert rep.caught_beyond_unit is None


def test_evaluate_buggy_sample_passes_unit_but_fails_deeper() -> None:
    rep = evaluate_file(
        "token_bucket",
        BUGGY / "l5_rounds_balance.py",
        model="demo_llm",
        sample_id=1,
    )
    assert rep.passed_unit is True
    assert rep.passed_all is False
    assert rep.first_failing_layer == 5
    assert rep.caught_beyond_unit == 5


def test_skipped_layer_counts_as_non_failure() -> None:
    rep = SampleReport(
        task="lru_cache",
        model="m",
        sample_id=0,
        impl_path="x.py",
        layers=_make_layers(skip={8}),
    )
    assert rep.passed_unit
    assert rep.passed_all
    assert rep.first_failing_layer is None


def test_summary_table_and_json_roundtrip(tmp_path: Path) -> None:
    samples = [
        SampleReport(
            task="token_bucket",
            model="model_a",
            sample_id=0,
            impl_path="a0.py",
            layers=_make_layers(),
            model_version="a-1.0",
            temperature=0.2,
            seed=42,
            timestamp="2026-12-08T00:00:00+00:00",
            prompt_sha256="deadbeef",
        ),
        SampleReport(
            task="token_bucket",
            model="model_a",
            sample_id=1,
            impl_path="a1.py",
            layers=_make_layers(fail={3, 5}),
            model_version="a-1.0",
            temperature=0.2,
            seed=42,
            timestamp="2026-12-08T00:00:01+00:00",
            prompt_sha256="deadbeef",
        ),
        SampleReport(
            task="token_bucket",
            model="model_b",
            sample_id=0,
            impl_path="b0.py",
            layers=_make_layers(fail={1, 6}),
            model_version="b-2.0",
            temperature=0.7,
            seed=99,
            timestamp="2026-12-08T00:00:02+00:00",
            prompt_sha256="cafebabe",
        ),
        SampleReport(
            task="token_bucket",
            model="model_b",
            sample_id=1,
            impl_path="b1.py",
            layers=_make_layers(fail={6}),
            model_version="b-2.0",
            temperature=0.7,
            seed=99,
            timestamp="2026-12-08T00:00:03+00:00",
            prompt_sha256="cafebabe",
        ),
    ]

    rows = summarize(samples)
    assert len(rows) == 2
    assert rows[0]["unit_pass_pct"] == 50.0 and rows[0]["all_pass_pct"] == 50.0
    assert rows[0]["first_caught_by"] == {"L3": 1}
    assert rows[1]["unit_pass_pct"] == 100.0 and rows[1]["all_pass_pct"] == 0.0
    assert rows[1]["unit_ok_deeper_fail_pct"] == 100.0
    assert rows[1]["first_caught_by"] == {"L1": 1, "L6": 1}
    assert rows[1]["failures_by_layer"] == {"L1": 1, "L6": 2}

    table = format_summary_table(samples)
    assert "Pass Unit (L3)" in table
    assert "Pass All (L1-L9)" in table
    assert "**TOTAL**" in table

    out_path = tmp_path / "run.json"
    save_report(samples, out_path)
    reloaded = load_report(out_path)
    assert reloaded == samples
