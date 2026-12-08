"""Differential test: implementation vs reference.py on the same random call sequence.

Every return value (or exception type) must match EXACTLY. This is safe because all
inputs are multiples of 1/64, so any correct implementation computes identical floats.
Unlike properties.py, time may go backwards and n may be invalid (0 or negative).
"""

from hypothesis import given, settings
from hypothesis import strategies as st

from . import properties as P
from .reference import TokenBucket as Reference

starts = st.integers(0, 64 * 100).map(lambda i: i / 64)
steps = st.integers(-64 * 2, 64 * 5).map(lambda i: i / 64)   # negative = time goes back
amounts = st.integers(-2, 64 * 25).map(lambda i: i / 64)     # includes invalid n <= 0
ops = st.lists(st.tuples(steps, st.sampled_from(["allow", "available"]), amounts), max_size=40)
common = settings(max_examples=500, deadline=None, database=None)


def call(fn, *args):
    """Return fn's result, or the exception's class name, so errors can be compared too."""
    try:
        return fn(*args)
    except Exception as e:  # noqa: BLE001 - any exception type is a comparable outcome
        return type(e).__name__


@common
@given(P.capacities, P.rates, starts, ops)
def test_matches_reference(TokenBucket, capacity, rate, start, op_list):
    ai, ref = TokenBucket(capacity, rate, now=start), Reference(capacity, rate, now=start)
    now = start
    for i, (dt, kind, n) in enumerate(op_list):
        now += dt
        args = (now, n) if kind == "allow" else (now,)
        got, want = call(getattr(ai, kind), *args), call(getattr(ref, kind), *args)
        assert got == want, f"call {i}: {kind}{args} returned {got!r}, reference {want!r}"


@common
@given(st.integers(-2, 3).map(lambda i: i / 2), st.integers(-2, 3).map(lambda i: i / 2))
def test_constructor_matches_reference(TokenBucket, capacity, rate):
    got, want = call(TokenBucket, capacity, rate), call(Reference, capacity, rate)
    if isinstance(want, str) or isinstance(got, str):  # at least one raised
        assert got == want, f"TokenBucket({capacity}, {rate}): {got!r}, reference {want!r}"
