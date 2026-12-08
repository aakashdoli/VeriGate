"""Trusted reference solution for the token-bucket task (see spec.md).

Kept deliberately small so it can be verified by reading; tests in test_reference.py.
"""


class TokenBucket:
    def __init__(self, capacity: float, rate: float, now: float = 0.0) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be > 0")
        if rate < 0:
            raise ValueError("rate must be >= 0")
        self.capacity = capacity
        self.rate = rate
        self.tokens = capacity  # rule 1: starts full
        self.last = now         # latest time seen (rule 5)

    def _refill(self, now: float) -> None:
        # max(0, ...) means time going backwards adds nothing (rule 5)
        elapsed = max(0.0, now - self.last)
        self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)  # rule 2
        self.last = max(self.last, now)  # never move "latest time" backwards

    def allow(self, now: float, n: float = 1.0) -> bool:
        if n <= 0:
            raise ValueError("n must be > 0")
        self._refill(now)
        if self.tokens >= n:  # rule 3 (n > capacity can never pass this)
            self.tokens -= n
            return True
        return False

    def available(self, now: float) -> float:
        self._refill(now)  # rule 4: refill only, never consume
        return self.tokens
