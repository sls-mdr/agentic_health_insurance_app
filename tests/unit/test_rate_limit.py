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


def test_limiter_per_session():
    limiter = RateLimiter(1, 0.0)
    assert limiter.allow("a") and not limiter.allow("a") and limiter.allow("b")
