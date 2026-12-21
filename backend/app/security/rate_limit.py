"""Thread-safe sliding-window in-memory rate limiter (no external broker required)."""

from __future__ import annotations

import threading
import time
from collections import deque


class SlidingWindowRateLimiter:
    """Bounded per-key sliding-window rate limiter suitable for single-node SOC deployments."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._events: dict[str, deque[float]] = {}

    def check(self, key: str, *, max_requests: int, window_seconds: int) -> tuple[bool, int]:
        """
        Check and record an attempt under `key`.
        Returns (allowed, retry_after_seconds).
        """
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            dq = self._events.setdefault(key, deque())
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= max_requests:
                retry = max(1, int(window_seconds - (now - dq[0])) + 1)
                return False, retry
            dq.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._events.clear()


login_rate_limiter = SlidingWindowRateLimiter()
