"""BUGGY on purpose (passes layers 3 and 4, caught by layer 5).

Rounds the balance to 2 decimals "to avoid floating-point noise". Every hand-written
test uses tidy numbers (0.5, 1, 3), so rounding changes nothing there; random
fractions like 1/64 expose that tokens appear or vanish.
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
        elapsed = max(0.0, now - self.last)
        # BUG: rounding silently creates or destroys up to 0.005 tokens per call
        self.tokens = round(min(self.capacity, self.tokens + elapsed * self.rate), 2)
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
