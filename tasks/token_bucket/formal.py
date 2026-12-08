"""Bounded formal verification contracts for token_bucket (CrossHair + Z3).

Named `formal.py` (not `test_formal.py`) so pytest ignores these PEP-316 contract
functions while CrossHair symbolically executes them inside the sandbox.
"""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path

from .reference import TokenBucket as Reference

HERE = Path(__file__).parent


def _load() -> type[Reference]:
    path = os.environ.get("VERIGATE_IMPL", str(HERE / "reference.py"))
    spec = importlib.util.spec_from_file_location("impl_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.TokenBucket  # type: ignore[no-any-return]


TokenBucket = _load()


def check_invalid_construction(cap_q: int, rate_q: int) -> None:
    """
    pre: -640 <= cap_q <= 640 and -640 <= rate_q <= 640
    pre: cap_q <= 0 or rate_q < 0
    post: True
    """
    try:
        TokenBucket(cap_q / 64.0, rate_q / 8.0)
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def check_invalid_n(n_q: int) -> None:
    """
    pre: -640 <= n_q <= 0
    post: True
    """
    b = TokenBucket(1.0, 1.0)
    try:
        b.allow(0.0, n_q / 64.0)
    except ValueError:
        return
    raise AssertionError("expected ValueError for n <= 0")


def check_drain_then_refill(
    cap_q: int, rate_q: int, t0_q: int, drain_q: int, t1_q: int, ask_q: int
) -> None:
    """
    pre: 1 <= drain_q <= cap_q <= 6400
    pre: 0 <= rate_q <= 800
    pre: -6400 <= t0_q < t1_q <= 6400
    pre: 1 <= ask_q <= 8000
    post: True
    """
    cap, rate = cap_q / 64.0, rate_q / 8.0
    t0, drain, t1, ask = t0_q / 64.0, drain_q / 64.0, t1_q / 64.0, ask_q / 64.0
    ai = TokenBucket(cap, rate, now=t0)
    ref = Reference(cap, rate, now=t0)
    assert ai.allow(t0, drain) == ref.allow(t0, drain)
    assert ai.available(t1) == ref.available(t1)
    assert ai.allow(t1, ask) == ref.allow(t1, ask)
    assert ai.available(t1) == ref.available(t1)


def check_backwards_then_forwards(
    cap_q: int, rate_q: int, t0_q: int, back_q: int, fwd_q: int
) -> None:
    """
    pre: 1 <= cap_q <= 6400 and 0 <= rate_q <= 800
    pre: -6400 <= t0_q <= 6400
    pre: 1 <= back_q <= 64000 and 1 <= fwd_q <= 6400
    post: True
    """
    cap, rate, t0 = cap_q / 64.0, rate_q / 8.0, t0_q / 64.0
    t_back, t_fwd = (t0_q - back_q) / 64.0, (t0_q + fwd_q) / 64.0
    ai = TokenBucket(cap, rate, now=t0)
    ref = Reference(cap, rate, now=t0)
    assert ai.allow(t0, cap) == ref.allow(t0, cap)
    assert ai.available(t_back) == ref.available(t_back)
    assert ai.available(t_fwd) == ref.available(t_fwd)


def check_real_float_allow(cap: float, n: float) -> None:
    """
    pre: 0.0 < n <= cap <= 1000.0
    post: True
    """
    ai = TokenBucket(cap, 1.0, now=0.0)
    ref = Reference(cap, 1.0, now=0.0)
    assert ai.allow(0.0, n) == ref.allow(0.0, n)
    assert abs(ai.available(0.0) - ref.available(0.0)) <= 1e-9 * cap
