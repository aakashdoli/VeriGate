"""BUGGY on purpose (caught by layer 3): tokens are never refilled.

Looks plausible and handles the first burst correctly, but `_refill` forgets to add
elapsed * rate, so after the bucket is drained it stays empty forever.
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
        self.last = max(self.last, now)  # BUG: time is tracked but no tokens are added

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
