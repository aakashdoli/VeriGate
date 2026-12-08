"""BUGGY on purpose (passes layers 3, 4, 5 and 6, caught by layer 7).

Converts all floats to integer nanoseconds (`SCALE = 1_000_000_000`) via
`round(x * SCALE)` to avoid float drift. Because 10^9 = 512 * 1_953_125, every
multiple of 1/64 and 1/8 (and every product 1/64 * 1/8 = 1/512) converts to an exact
integer number of nanoseconds! Thus it behaves identically to reference.py on all
unit tests, BDD scenarios, 1/64-grid properties, and differential tests.

Yet on arbitrary finite floats in layer 7:
  1. Huge values (e.g. 1e300) overflow float64 when multiplied by 1e9, crashing
     `round(...)` with `OverflowError`.
  2. Sub-nanosecond capacities or requests (e.g. 1e-10) round to 0, letting `allow()`
     succeed infinitely many times at zero cost.
"""

SCALE = 1_000_000_000


class TokenBucket:
    def __init__(self, capacity: float, rate: float, now: float = 0.0) -> None:
        if capacity <= 0 or rate < 0:
            raise ValueError("bad arguments")
        self.cap = round(capacity * SCALE)
        self.rate = round(rate * SCALE)
        self.tokens = self.cap
        self.last = round(now * SCALE)

    def _refill(self, now_ns: int) -> None:
        elapsed = max(0, now_ns - self.last)
        added = (elapsed * self.rate) // SCALE
        self.tokens = min(self.cap, self.tokens + added)
        self.last = max(self.last, now_ns)

    def allow(self, now: float, n: float = 1.0) -> bool:
        if n <= 0:
            raise ValueError("n must be > 0")
        self._refill(round(now * SCALE))
        need = round(n * SCALE)
        if self.tokens >= need:
            self.tokens -= need
            return True
        return False

    def available(self, now: float) -> float:
        self._refill(round(now * SCALE))
        return self.tokens / SCALE
