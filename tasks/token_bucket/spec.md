# Task: Token-bucket rate limiter

Write a Python 3.11 module that defines a class `TokenBucket`. Use only the standard library.
Do not read the system clock: the caller always passes the current time.

## Interface

```python
class TokenBucket:
    def __init__(self, capacity: float, rate: float, now: float = 0.0) -> None: ...
    def allow(self, now: float, n: float = 1.0) -> bool: ...
    def available(self, now: float) -> float: ...
```

## Behaviour

1. The bucket holds at most `capacity` tokens. It starts **full** at time `now`.
2. Tokens refill **continuously** at `rate` tokens per second: after `dt` seconds,
   `rate * dt` tokens are added (fractions allowed), but the total never exceeds `capacity`.
3. `allow(now, n)` first refills up to time `now`, then:
   - if at least `n` tokens are available, removes `n` tokens and returns `True`;
   - otherwise removes nothing and returns `False`.
   A request with `n > capacity` can never succeed and returns `False`.
4. `available(now)` refills up to time `now` and returns the current number of tokens.
   It never removes tokens.
5. Time may go backwards (`now` smaller than a previously seen time). In that case no tokens
   are added, and the bucket keeps remembering the **latest** time it has seen, so that the
   same interval is never counted twice.

## Errors

Raise `ValueError` if `capacity <= 0`, if `rate < 0`, or if `n <= 0`.
`rate == 0` is allowed (the bucket never refills).
Inputs are finite numbers; other inputs are undefined behaviour.
