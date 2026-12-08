"""Invariants of the token bucket, usable against ANY implementation (class passed in).

Inputs are multiples of 1/64 (and rates of 1/8), so all arithmetic is exact in binary
floating point: a failure is a real bug, never rounding noise.
"""
from hypothesis import strategies as st

capacities = st.integers(1, 64 * 20).map(lambda i: i / 64)
rates = st.integers(0, 8 * 10).map(lambda i: i / 8)
steps = st.integers(0, 64 * 5).map(lambda i: i / 64)        # time between calls, >= 0
amounts = st.integers(1, 64 * 25).map(lambda i: i / 64)     # n > 0, sometimes > capacity
# One operation = (time step, "allow" or "available", n)
ops = st.lists(st.tuples(steps, st.sampled_from(["allow", "available"]), amounts), max_size=40)


def run(cls, capacity, rate, op_list):
    """Apply operations with non-decreasing time. Yields (now, kind, n, result)."""
    b, now = cls(capacity, rate), 0.0
    for dt, kind, n in op_list:
        now += dt
        result = b.allow(now, n) if kind == "allow" else b.available(now)
        yield b, now, kind, n, result


def check_tokens_in_bounds(cls, capacity, rate, op_list):
    """P1: 0 <= available <= capacity, always."""
    for b, now, *_ in run(cls, capacity, rate, op_list):
        assert 0 <= b.available(now) <= capacity


def check_rate_limit(cls, capacity, rate, op_list):
    """P2 (the safety property): granted tokens over [0, t] <= capacity + rate * t."""
    granted = 0.0
    for _, now, kind, n, result in run(cls, capacity, rate, op_list):
        if kind == "allow" and result:
            granted += n
        assert granted <= capacity + rate * now


def check_decision_matches_balance(cls, capacity, rate, op_list):
    """P3: allow succeeds iff enough tokens; success removes exactly n, failure removes 0."""
    b, now = cls(capacity, rate), 0.0
    for dt, _, n in op_list:
        now += dt
        before = b.available(now)
        ok = b.allow(now, n)
        assert ok == (before >= n)
        assert b.available(now) == (before - n if ok else before)


def check_refill_liveness(cls, capacity, rate, wait):
    """P4: after draining, waiting `wait` seconds gives exactly rate*wait tokens to spend.

    n is built as rate*wait (a product, exact for our inputs) rather than wait = n/rate
    (a division, which can round) so the check itself never introduces float error.
    """
    n = rate * wait
    if n <= 0 or n > capacity:
        return
    b = cls(capacity, rate)
    assert b.allow(0, capacity)
    assert b.allow(wait, n)
