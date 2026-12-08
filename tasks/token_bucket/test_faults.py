"""Network fault simulation tests for token_bucket.

Simulates operational faults: packet loss gaps, queuing stalls with burst flushes,
severely delayed out-of-order packets, duplicate-timestamp retries, and clock
jitter / NTP rollbacks.
"""

from hypothesis import given, settings
from hypothesis import strategies as st

from . import properties as P
from .reference import TokenBucket as Reference

common = settings(max_examples=200, deadline=None, database=None)

starts = st.integers(0, 64 * 500).map(lambda i: i / 64)
fault_steps = st.one_of(
    st.integers(0, 64 * 2).map(lambda i: i / 64),          # normal arrival / same-ms retry
    st.integers(-32, 32).map(lambda i: i / 64),            # +-0.5s clock jitter / minor reorder
    st.integers(64 * 10, 64 * 300).map(lambda i: i / 64),  # packet loss gap / link stall (10..300s)
    st.integers(-64 * 300, -64 * 10).map(lambda i: i / 64),  # severe stale packet / NTP rollback
)
events = st.lists(
    st.tuples(fault_steps, st.sampled_from(["allow", "available"]), P.amounts),
    min_size=1,
    max_size=120,
)


def test_stale_delayed_packet_does_not_reset_clock(TokenBucket):
    """Severe delay + out-of-order delivery must not rewind the bucket's clock."""
    b = TokenBucket(10.0, 1.0, now=0.0)
    assert b.allow(0.0, 10.0)
    for t in (20.0, 40.0, 60.0, 80.0):
        assert b.allow(t, 10.0)
    # Stale packet delayed 75s behind a route flap arrives out of order with t=5.0
    assert not b.allow(5.0, 1.0)
    # Fresh packet arrives 1s after t=80.0: only 1.0 token could have refilled
    assert b.available(81.0) == 1.0
    assert not b.allow(81.0, 5.0)


def test_network_stall_and_burst_flush(TokenBucket):
    """Queuing delay + sudden burst drain never creates credit above capacity."""
    b = TokenBucket(10.0, 2.0, now=0.0)
    assert b.allow(0.0, 10.0)
    # Link stalls for 120s, queuing 50 single-token packets that flush together at t=120.0
    decisions = [b.allow(120.0, 1.0) for _ in range(50)]
    assert decisions.count(True) == 10
    assert decisions.count(False) == 40
    # Steady 5 req/s over the next 10s allows exactly rate * 10s = 20 packets
    steady = [b.allow(float(t), 1.0) for t in range(121, 131) for _ in range(5)]
    assert steady.count(True) == 20


def test_packet_loss_and_duplicate_timestamp_retries(TokenBucket):
    """Silent loss gaps and zero-dt retry bursts must match reference exactly."""
    ai = TokenBucket(6.0, 1.5, now=10.0)
    ref = Reference(6.0, 1.5, now=10.0)
    schedule = [
        (10.0, 4.0),
        (10.0, 2.0),
        (10.0, 1.0),
        # Silent packet loss gap until t=14.0, followed by burst of duplicate-timestamp retries
        (14.0, 3.0),
        (14.0, 3.0),
        (14.0, 1.0),
        (14.0, 1.0),
        # Another loss gap until t=35.0, then burst
        (35.0, 2.0),
        (35.0, 2.0),
        (35.0, 2.0),
        (35.0, 1.0),
    ]
    for t, cost in schedule:
        assert ai.allow(t, cost) == ref.allow(t, cost)
        assert ai.available(t) == ref.available(t)


@common
@given(P.capacities, P.rates, starts, events)
def test_faulty_network_channel_stream(TokenBucket, capacity, rate, start, event_list):
    """Hypothesis-driven network fault injector on the exact 1/64 grid."""
    ai = TokenBucket(capacity, rate, now=start)
    ref = Reference(capacity, rate, now=start)
    now = start
    latest = start
    granted = 0.0
    for i, (dt, kind, n) in enumerate(event_list):
        now += dt
        latest = max(latest, now)
        if kind == "allow":
            got, want = ai.allow(now, n), ref.allow(now, n)
            if got:
                granted += n
        else:
            got, want = ai.available(now), ref.available(now)
        assert granted <= capacity + rate * (latest - start)
        assert got == want, f"packet {i} at t={now}: {kind} returned {got!r}, reference {want!r}"
