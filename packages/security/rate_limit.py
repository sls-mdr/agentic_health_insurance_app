"""In-process token buckets (design 6.17: a single API instance is enough).

The API keeps two limiters (see orchestrator_api/service.py): one per insured person and one
per client IP. A new session therefore does not reset the limit, and switching profiles
does not escape the IP limit.
"""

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

    def _refill(self) -> float:
        now = self._clock()
        self._tokens = min(self.capacity, self._tokens + (now - self._last) * self.refill_per_s)
        self._last = now
        return now

    def take(self) -> bool:
        self._refill()
        if self._tokens >= 1:
            self._tokens -= 1
            return True
        return False

    def is_full(self) -> bool:
        """A full bucket behaves exactly like a new one, so it can be dropped."""
        self._refill()
        return self._tokens >= self.capacity


class RateLimiter:
    """One bucket per key. Buckets that have refilled completely are removed, at most once
    per `sweep_every_s`, so memory only holds keys that were active recently."""

    def __init__(self, capacity: int, refill_per_s: float, sweep_every_s: float = 60.0,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self._capacity = capacity
        self._refill = refill_per_s
        self._clock = clock
        self._sweep_every_s = sweep_every_s
        self._next_sweep = clock() + sweep_every_s
        self._buckets: dict[str, TokenBucket] = {}

    def allow(self, key: str) -> bool:
        self._maybe_sweep()
        bucket = self._buckets.get(key)
        if bucket is None:
            bucket = self._buckets[key] = TokenBucket(self._capacity, self._refill,
                                                      clock=self._clock)
        return bucket.take()

    def __len__(self) -> int:
        return len(self._buckets)

    def _maybe_sweep(self) -> None:
        now = self._clock()
        if now < self._next_sweep:
            return
        self._next_sweep = now + self._sweep_every_s
        for key in [k for k, b in self._buckets.items() if b.is_full()]:
            del self._buckets[key]
