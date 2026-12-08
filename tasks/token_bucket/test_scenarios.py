"""Step definitions: glue between the sentences in scenarios.feature and Python.

`{x:g}` in a step pattern captures a number (int or float) and passes it as an argument.
`target_fixture="bucket"` stores the return value so later steps can ask for `bucket`.
"""

from pytest_bdd import given, parsers, scenarios, then, when

scenarios("scenarios.feature")  # turn every scenario in the file into a pytest test


@given(
    parsers.parse("a bucket with capacity {capacity:g} and rate {rate:g} per second at time {t:g}"),
    target_fixture="bucket",
)
def new_bucket(TokenBucket, capacity, rate, t):
    return TokenBucket(capacity, rate, now=t)


@given(parsers.parse("all {n:g} tokens are taken at time {t:g}"))
def take_all(bucket, n, t):
    assert bucket.allow(t, n)


@when(parsers.parse("{k:d} requests of 1 token arrive at time {t:g}"), target_fixture="decisions")
def burst(bucket, k, t):
    return [bucket.allow(t) for _ in range(k)]


@when(parsers.parse("a request for {n:g} tokens arrives at time {t:g}"), target_fixture="decisions")
def one_request(bucket, n, t):
    return [bucket.allow(t, n)]


@when(parsers.parse("the balance is checked at time {t:g}"))
def check_balance(bucket, t):
    bucket.available(t)


@then(parsers.parse("{allowed:d} requests are allowed and {rejected:d} rejected"))
def count_decisions(decisions, allowed, rejected):
    assert decisions.count(True) == allowed and decisions.count(False) == rejected


@then("it is rejected")
def rejected(decisions):
    assert decisions == [False]


@then(parsers.parse("{n:g} tokens are available at time {t:g}"))
def tokens_available(bucket, n, t):
    assert bucket.available(t) == n
