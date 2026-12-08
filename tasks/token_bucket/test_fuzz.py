"""Fuzz tests: throw messy, unconstrained finite floats at the implementation.

Layers 5 and 6 restrict inputs to multiples of 1/64 and 1/8 so arithmetic is exact.
Fuzzing leaves that clean grid and throws messy IEEE-754 finite floats (ugly
decimals like 0.1, tiny values like 1e-12 and subnormals, huge numbers up to ±1e300,
negative start times, invalid <= 0 inputs, and 100-step sequences) to uncover
unexpected crashes, NaN/inf leaks, and quantization or scale bugs.
"""

import math

from hypothesis import given, settings
from hypothesis import strategies as st

common = settings(max_examples=300, deadline=None, database=None)

# [-1e300, 1e300] covers subnormals and extreme magnitudes while avoiding
# now - last overflowing float64 (1.797e308) into inf * 0.0 == NaN on valid code.
any_float = st.floats(min_value=-1e300, max_value=1e300, allow_nan=False, allow_infinity=False)
fuzz_ops = st.lists(
    st.tuples(any_float, st.sampled_from(["allow", "available"]), any_float),
    max_size=60,
)

pos = st.floats(min_value=1e-12, max_value=1e6, allow_nan=False, allow_infinity=False)
rates = st.floats(min_value=0.0, max_value=1e6, allow_nan=False, allow_infinity=False)
times = st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False)
steps = st.floats(min_value=-10.0, max_value=100.0, allow_nan=False, allow_infinity=False)
ugly_ops = st.lists(
    st.tuples(steps, st.sampled_from(["allow", "available"]), pos),
    max_size=100,
)


@common
@given(any_float, any_float, any_float, fuzz_ops)
def test_no_unexpected_crash_or_nan(TokenBucket, capacity, rate, start, op_list):
    try:
        b = TokenBucket(capacity, rate, now=start)
    except ValueError:
        assert capacity <= 0 or rate < 0
        return
    assert capacity > 0 and rate >= 0
    eps = 1e-9 * capacity
    for now, kind, n in op_list:
        if kind == "allow":
            try:
                ok = b.allow(now, n)
            except ValueError:
                assert n <= 0
                continue
            assert n > 0 and isinstance(ok, bool)
        else:
            avail = b.available(now)
            assert isinstance(avail, (int, float)) and math.isfinite(avail)
            assert -eps <= avail <= capacity + eps


@common
@given(pos, rates, times, ugly_ops)
def test_ugly_floats_respect_invariants(TokenBucket, capacity, rate, start, op_list):
    b = TokenBucket(capacity, rate, now=start)
    assert abs(b.available(start) - capacity) <= 1e-9 * capacity
    now = start
    latest = start
    granted = 0.0
    # Do not call available() before allow(), so allow()'s own refill path runs with dt != 0.
    for dt, kind, n in op_list:
        now += dt
        latest = max(latest, now)
        eps = 1e-7 * max(capacity, granted, rate * (latest - start))
        if kind == "allow":
            ok = b.allow(now, n)
            assert isinstance(ok, bool)
            if ok:
                assert n <= capacity + eps
                granted += n
        else:
            avail = b.available(now)
            assert math.isfinite(avail)
            assert -eps <= avail <= capacity + eps
        assert granted <= capacity + rate * (latest - start) + eps

    avail_end = b.available(latest)
    eps = 1e-7 * max(capacity, granted, rate * (latest - start))
    assert math.isfinite(avail_end) and -eps <= avail_end <= capacity + eps
    assert granted + avail_end <= capacity + rate * (latest - start) + eps
