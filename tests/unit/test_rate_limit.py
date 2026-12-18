import pytest

from security.rate_limit import RateLimiter, TokenBucket

pytestmark = pytest.mark.unit


def test_token_bucket_refills():
    now = [0.0]
    b = TokenBucket(2, 1.0, clock=lambda: now[0])
    assert b.take() and b.take() and not b.take()
    now[0] = 1.0
    assert b.take()


def test_bucket_never_exceeds_capacity():
    now = [0.0]
    b = TokenBucket(2, 1.0, clock=lambda: now[0])
    now[0] = 100.0
    assert b.take() and b.take() and not b.take()


def test_limiter_per_key():
    limiter = RateLimiter(1, 0.0)
    assert limiter.allow("a") and not limiter.allow("a") and limiter.allow("b")


def test_full_buckets_are_swept():
    now = [0.0]
    limiter = RateLimiter(2, 1.0, sweep_every_s=10, clock=lambda: now[0])
    for key in ("a", "b", "c"):
        limiter.allow(key)
    assert len(limiter) == 3
    now[0] = 11.0  # all three refilled long ago
    limiter.allow("d")
    assert len(limiter) == 1


def test_sweep_keeps_buckets_that_are_still_empty():
    now = [0.0]
    limiter = RateLimiter(2, 0.01, sweep_every_s=10, clock=lambda: now[0])
    assert limiter.allow("a") and limiter.allow("a") and not limiter.allow("a")
    now[0] = 11.0  # refilled only 0.11 tokens: dropping it would reset the limit
    limiter.allow("other")
    assert not limiter.allow("a")


def test_sweep_does_not_run_on_every_call():
    now = [0.0]
    limiter = RateLimiter(1, 1.0, sweep_every_s=10, clock=lambda: now[0])
    limiter.allow("a")
    now[0] = 5.0
    limiter.allow("b")
    assert len(limiter) == 2
