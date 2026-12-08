"""BUGGY on purpose (passes layers 3, 4, 5, 6, 7 and 8, caught by layer 9).

Uses Python truthiness (`if not now: return`) as a shortcut to skip refilling when
no timestamp is passed, forgetting that `0.0` is falsy in Python.

Why layers 3-8 all miss it:
  - Whenever `start >= 0.0` (all of layers 3, 4, 5, 6, and 8), any later call with
    `now == 0.0` satisfies `now <= self.last`, so `elapsed` would be `0.0` anyway —
    returning early has zero observable effect.
  - In layer 7 (`test_fuzz.py`), `start` can be negative, so crossing `now == 0.0`
    from below would expose the bug, but random continuous float sampling has
    probability ~2^-53 of hitting exact `0.0`.

CrossHair + Z3 inspects the `if not now:` branch symbolically, solves `t0 < 0` and
`t1 == 0.0`, and finds the exact counterexample in seconds.
"""


class TokenBucket:
    def __init__(self, capacity: float, rate: float, now: float = 0.0) -> None:
        if capacity <= 0 or rate < 0:
            raise ValueError("bad arguments")
        self.capacity = capacity
        self.rate = rate
        self.tokens = capacity
        self.last = now

    def _refill(self, now: float) -> None:
        if not now:  # BUG: Python truthiness treats timestamp 0.0 as falsy!
            return
        elapsed = max(0.0, now - self.last)
        self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
        self.last = max(self.last, now)

    def allow(self, now: float, n: float = 1.0) -> bool:
        if n <= 0:
            raise ValueError("n must be > 0")
        self._refill(now)
        if self.tokens >= n:
            self.tokens -= n
            return True
        return False

    def available(self, now: float) -> float:
        self._refill(now)
        return self.tokens
