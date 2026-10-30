"""In-process token bucket per session (design 6.17: single node is enough)."""

import time
from collections.abc import Callable


class TokenBucket:
    def __init__(self, capacity: int, refill_per_s: float,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.capacity = capacity
        self.refill_per_s = refill_per_s
        self._clock = clock
        self._tokens = float(capacity)
        self._last = clock()

    def take(self) -> bool:
        now = self._clock()
        self._tokens = min(self.capacity, self._tokens + (now - self._last) * self.refill_per_s)
        self._last = now
        if self._tokens >= 1:
            self._tokens -= 1
            return True
        return False


class RateLimiter:
    def __init__(self, capacity: int, refill_per_s: float) -> None:
        self._capacity = capacity
        self._refill = refill_per_s
        self._buckets: dict[str, TokenBucket] = {}

    def allow(self, session_id: str) -> bool:
        bucket = self._buckets.get(session_id)
        if bucket is None:
            bucket = self._buckets[session_id] = TokenBucket(self._capacity, self._refill)
        return bucket.take()
