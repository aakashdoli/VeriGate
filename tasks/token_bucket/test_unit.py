"""Hand-written example tests, one group per numbered rule in spec.md."""
import pytest


# Rule 1: starts full
def test_starts_full(TokenBucket):
    assert TokenBucket(5, 1).available(0) == 5


def test_start_time_is_respected(TokenBucket):
    b = TokenBucket(5, 1, now=100.0)
    assert b.allow(100.0, 5)
    assert b.available(102.0) == 2  # refill counted from t=100, not t=0


# Rule 2: continuous refill, capped at capacity
def test_fractional_refill(TokenBucket):
    b = TokenBucket(4, 2)
    b.allow(0, 4)
    assert b.available(0.25) == 0.5


def test_refill_capped(TokenBucket):
    b = TokenBucket(4, 2)
    b.allow(0, 1)
    assert b.available(1000) == 4


def test_zero_rate_never_refills(TokenBucket):
    b = TokenBucket(2, 0)
    assert b.allow(0, 2)
    assert not b.allow(1e6)


# Rule 3: allow consumes n or nothing
def test_burst_then_reject(TokenBucket):
    b = TokenBucket(3, 1)
    assert [b.allow(0) for _ in range(4)] == [True, True, True, False]


def test_exact_amount_is_enough(TokenBucket):
    b = TokenBucket(3, 1)
    assert b.allow(0, 3)  # tokens >= n, not >


def test_rejection_consumes_nothing(TokenBucket):
    b = TokenBucket(3, 1)
    assert not b.allow(0, 3.5)
    assert b.available(0) == 3


def test_n_above_capacity_always_rejected(TokenBucket):
    b = TokenBucket(3, 1)
    assert not b.allow(1000, 4)


# Rule 4: available never consumes
def test_available_is_read_only(TokenBucket):
    b = TokenBucket(3, 1)
    b.available(0)
    b.available(0)
    assert b.allow(0, 3)


# Rule 5: time going backwards
def test_backwards_time_adds_nothing(TokenBucket):
    b = TokenBucket(3, 1, now=10)
    b.allow(10, 3)
    assert b.available(5) == 0


def test_backwards_time_does_not_double_count(TokenBucket):
    b = TokenBucket(3, 1)
    b.allow(1.0, 3)
    b.available(0.5)               # goes back in time
    assert b.available(2.0) == 1   # only 1.0 -> 2.0 counts (a naive impl gives 1.5)


# Errors
@pytest.mark.parametrize("capacity, rate", [(0, 1), (-1, 1), (1, -0.5)])
def test_bad_construction(TokenBucket, capacity, rate):
    with pytest.raises(ValueError):
        TokenBucket(capacity, rate)


@pytest.mark.parametrize("n", [0, -1])
def test_bad_n(TokenBucket, n):
    with pytest.raises(ValueError):
        TokenBucket(1, 1).allow(0, n)
