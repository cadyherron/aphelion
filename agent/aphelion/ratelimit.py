"""In-memory guardrails for the paid /chat endpoint.

Two limits:
- per client IP: at most N chats per rolling minute (stops one bot from draining credits)
- global: at most M chats per UTC day (circuit breaker on total model spend)

State is per process. That's deliberate: agent-api runs with max_instances=1, so these
limits are effectively global, with no Redis/Firestore dependency. If the service ever
scales out, the daily cap becomes per-instance (worst case: instances × M) and should
move to a shared store.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable, Deque, Dict, Optional

WINDOW_S = 60.0
MAX_TRACKED_IPS = 10_000


@dataclass
class Rejection:
    reason: str
    retry_after_s: int


class RateLimiter:
    def __init__(self, per_ip_per_minute: int, daily_limit: int, clock: Callable[[], float] = time.time):
        self.per_ip_per_minute = per_ip_per_minute
        self.daily_limit = daily_limit
        self._clock = clock
        self._lock = threading.Lock()
        self._hits: Dict[str, Deque[float]] = {}
        self._day = ""
        self._day_count = 0

    def _today(self, now: float) -> str:
        return datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y-%m-%d")

    @staticmethod
    def _seconds_to_utc_midnight(now: float) -> int:
        dt = datetime.fromtimestamp(now, tz=timezone.utc)
        midnight = (dt + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        return max(1, int((midnight - dt).total_seconds()))

    def check(self, client_ip: str) -> Optional[Rejection]:
        """Record a request if allowed; return a Rejection if not."""
        now = self._clock()
        with self._lock:
            today = self._today(now)
            if today != self._day:
                self._day, self._day_count = today, 0
            if self._day_count >= self.daily_limit:
                return Rejection("daily", self._seconds_to_utc_midnight(now))

            hits = self._hits.get(client_ip)
            if hits is None:
                if len(self._hits) >= MAX_TRACKED_IPS:
                    self._evict_idle(now)
                hits = self._hits[client_ip] = deque()
            while hits and now - hits[0] >= WINDOW_S:
                hits.popleft()
            if len(hits) >= self.per_ip_per_minute:
                return Rejection("per_ip", max(1, int(WINDOW_S - (now - hits[0])) + 1))

            hits.append(now)
            self._day_count += 1
            return None

    def _evict_idle(self, now: float) -> None:
        idle = [ip for ip, h in self._hits.items() if not h or now - h[-1] >= WINDOW_S]
        for ip in idle:
            del self._hits[ip]
        if len(self._hits) >= MAX_TRACKED_IPS:  # still full: drop everything rather than grow unbounded
            self._hits.clear()


def client_ip(forwarded_for: Optional[str], peer: Optional[str]) -> str:
    """Best-effort client IP behind Cloud Run.

    Google's front end appends the real client address to X-Forwarded-For, so the
    rightmost entry is the trustworthy one; anything to its left is client-supplied
    and could be spoofed to dodge the per-IP limit.
    """
    if forwarded_for:
        last = forwarded_for.split(",")[-1].strip()
        if last:
            return last
    return peer or "unknown"
