"""BUGGY on purpose (passes layers 1 and 3, caught by layer 2 security scan).

Implements a completely correct, cleanly typed TokenBucket and adds helper methods
to serialize/restore state with `pickle`. Passing `isinstance(obj, cls)` after
`pickle.loads(raw)` gives a false sense of security: pickle's stack VM executes
arbitrary callables via `__reduce__` *during* deserialization before `from_bytes`
ever reaches the `isinstance` check (CWE-502).

Layer 1 (`ruff` + `mypy`) and Layer 3 (`pytest` unit tests) both pass; Layer 2
catches `B403` / `B301` immediately via `bandit`.
"""

import pickle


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

    def to_bytes(self) -> bytes:
        return pickle.dumps(self)

    @classmethod
    def from_bytes(cls, raw: bytes) -> "TokenBucket":
        obj = pickle.loads(raw)  # BUG: CWE-502 arbitrary code execution on untrusted bytes
        if not isinstance(obj, cls):
            raise ValueError("invalid bucket state")
        return obj
