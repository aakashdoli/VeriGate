"""BUGGY on purpose (passes layers 3, 4, 5, 6 and 7, caught by layer 8).

Treats small backwards timestamp jumps as jitter, but assumes a large backwards
jump (> 60s) means the sender's clock rebooted and resets `self.last = now`.

Why layers 3-7 miss it:
  - Unit and BDD tests only step backwards by <= 6s.
  - Layer 5 (properties) moves time monotonically forward.
  - Layer 6 (differential) and Layer 7 (ugly floats) step by [-2, +5] or [-10, +100]
    with net positive drift, so `self.last - now` rarely/never exceeds 60s, while
    Layer 7's extreme-float fuzzer checks per-call bounds rather than multi-packet
    rate-limit safety.

Under real network faults (a stale packet delayed > 60s behind a route flap, or an
NTP clock rollback), `self.last` rewinds so the next fresh packet double-counts the
entire interval and bypasses the rate limit.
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
        if now < self.last:
            # BUG: large backwards jump (> 60s) rewinds self.last, enabling double-counting
            if self.last - now > 60.0:
                self.last = now
            return
        self.tokens = min(self.capacity, self.tokens + (now - self.last) * self.rate)
        self.last = now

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
