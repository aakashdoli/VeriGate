"""BUGGY on purpose (passes layer 3 unit tests, caught by layer 1 static analysis).

Contains a broken type annotation (`now: float = None`) and an unreached fallback
branch calling an undefined function `current_time()`. Because `allow()` and
`available()` always pass a float `now` to `_refill(now)`, every runtime test
passes — yet static analysis catches both the undefined name (`F821`) and the
incompatible default type (`None` for `float`) in <0.5s without executing a line.
"""


class TokenBucket:
    def __init__(self, capacity: float, rate: float, now: float = 0.0) -> None:
        if capacity <= 0 or rate < 0:
            raise ValueError("bad arguments")
        self.capacity = capacity
        self.rate = rate
        self.tokens = capacity
        self.last = now

    def _refill(self, now: float = None) -> None:
        if now is None:
            now = current_time()  # BUG: undefined name `current_time`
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
