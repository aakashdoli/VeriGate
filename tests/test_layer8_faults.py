"""Layer 8 must pass the reference and catch a bug that layers 3 to 7 miss."""

from pathlib import Path

from verigate.layers import bdd, differential, faults, fuzz, properties, unit
from verigate.layers.base import TASKS

BUGGY = Path(__file__).parent / "buggy" / "token_bucket"


def test_reference_passes() -> None:
    r = faults.check("token_bucket", TASKS / "token_bucket" / "reference.py")
    assert r.passed, r.details


def test_clock_reset_heuristic_passes_layers_3_to_7_but_fails_faults() -> None:
    impl = BUGGY / "l8_clock_reset_heuristic.py"
    for layer in (unit, bdd, properties, differential, fuzz):
        assert layer.check("token_bucket", impl).passed, layer.NAME
    r = faults.check("token_bucket", impl)
    assert r.status == "fail"
    assert (
        "test_stale_delayed_packet_does_not_reset_clock" in r.details
        or "test_faulty_network_channel_stream" in r.details
    )


def test_task_without_fault_suite_is_skipped() -> None:
    r = faults.check("no_such_task", TASKS / "token_bucket" / "reference.py")
    assert r.status == "skipped"
