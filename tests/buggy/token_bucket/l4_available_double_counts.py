"""BUGGY on purpose (passes layer 3, caught by layer 4).

`available()` adds the refilled tokens but forgets to move `last` forward, so every
call re-adds the time since the last `allow()`. The unit tests never call `available()`
twice after a refill, so they miss it.
"""


class TokenBucket:
    def __init__(self, capacity: float, rate: float, now: float = 0.0) -> None:
        if capacity <= 0 or rate < 0:
            raise ValueError("bad arguments")
        self.capacity = capacity
        self.rate = rate
        self.tokens = capacity
        self.last = now

    def allow(self, now: float, n: float = 1.0) -> bool:
        if n <= 0:
            raise ValueError("n must be > 0")
        elapsed = max(0.0, now - self.last)
        self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
        self.last = max(self.last, now)
        if self.tokens >= n:
            self.tokens -= n
            return True
        return False

    def available(self, now: float) -> float:
        elapsed = max(0.0, now - self.last)
        self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
        return self.tokens  # BUG: self.last is not updated, so time is counted again
