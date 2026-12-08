"""Runs the invariants in properties.py with Hypothesis-generated inputs."""
from hypothesis import given, settings

from . import properties as P

common = settings(max_examples=300, deadline=None)


@common
@given(P.capacities, P.rates, P.ops)
def test_tokens_in_bounds(TokenBucket, capacity, rate, ops):
    P.check_tokens_in_bounds(TokenBucket, capacity, rate, ops)


@common
@given(P.capacities, P.rates, P.ops)
def test_rate_limit(TokenBucket, capacity, rate, ops):
    P.check_rate_limit(TokenBucket, capacity, rate, ops)


@common
@given(P.capacities, P.rates, P.ops)
def test_decision_matches_balance(TokenBucket, capacity, rate, ops):
    P.check_decision_matches_balance(TokenBucket, capacity, rate, ops)


@common
@given(P.capacities, P.rates, P.steps)
def test_refill_liveness(TokenBucket, capacity, rate, wait):
    P.check_refill_liveness(TokenBucket, capacity, rate, wait)
