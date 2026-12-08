"""BUGGY on purpose (passes layers 3, 4 and 5, caught by layer 6).

When allow() rejects, it advances the clock but throws away the tokens refilled since
the last call. The bucket is too stingy: it never breaks the safety invariants of
layer 5, and no hand-written test rejects a request after time has passed.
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
        refilled = min(self.capacity, self.tokens + elapsed * self.rate)
        self.last = max(self.last, now)
        if refilled >= n:
            self.tokens = refilled - n
            return True
        return False  # BUG: `refilled` is discarded, but `last` already moved forward

    def available(self, now: float) -> float:
        elapsed = max(0.0, now - self.last)
        self.tokens = min(self.capacity, self.tokens + elapsed * self.rate)
        self.last = max(self.last, now)
        return self.tokens
