from datetime import datetime, timezone

from aphelion.ratelimit import RateLimiter, client_ip


class FakeClock:
    def __init__(self, t: float):
        self.t = t

    def __call__(self) -> float:
        return self.t


NOON = datetime(2026, 12, 8, 12, 0, tzinfo=timezone.utc).timestamp()


def test_per_ip_limit_and_window_reset():
    clock = FakeClock(NOON)
    rl = RateLimiter(per_ip_per_minute=3, daily_limit=100, clock=clock)
    assert all(rl.check("1.1.1.1") is None for _ in range(3))
    rej = rl.check("1.1.1.1")
    assert rej and rej.reason == "per_ip" and 1 <= rej.retry_after_s <= 61
    assert rl.check("2.2.2.2") is None  # other clients unaffected
    clock.t += 60
    assert rl.check("1.1.1.1") is None


def test_rejected_requests_do_not_count():
    clock = FakeClock(NOON)
    rl = RateLimiter(per_ip_per_minute=1, daily_limit=2, clock=clock)
    assert rl.check("a") is None
    assert rl.check("a").reason == "per_ip"
    assert rl.check("b") is None  # still under the daily limit of 2


def test_daily_limit_resets_at_utc_midnight():
    clock = FakeClock(NOON)
    rl = RateLimiter(per_ip_per_minute=100, daily_limit=2, clock=clock)
    assert rl.check("a") is None and rl.check("b") is None
    rej = rl.check("c")
    assert rej and rej.reason == "daily" and rej.retry_after_s == 12 * 3600
    clock.t += 12 * 3600
    assert rl.check("c") is None


def test_client_ip_uses_rightmost_forwarded_entry():
    # Leftmost entries are client-supplied; the front end appends the real address.
    assert client_ip("6.6.6.6, 203.0.113.9", "10.0.0.1") == "203.0.113.9"
    assert client_ip("203.0.113.9", None) == "203.0.113.9"
    assert client_ip(None, "10.0.0.1") == "10.0.0.1"
    assert client_ip("", None) == "unknown"
