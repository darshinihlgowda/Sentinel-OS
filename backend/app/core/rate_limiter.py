"""Sliding-window rate limiter for SENTINEL OS gateway and auth endpoints."""

from collections import defaultdict, deque
import threading
import time


class RateLimitExceededError(Exception):
    """Raised when a caller exceeds the configured requests-per-minute quota."""

    def __init__(self, retry_after_seconds: int) -> None:
        self.retry_after_seconds = max(1, retry_after_seconds)
        super().__init__(
            f"Rate limit exceeded. Retry after {self.retry_after_seconds} second(s)."
        )


class SlidingWindowRateLimiter:
    """Thread-safe 60-second sliding-window rate limiter."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, bucket: str, key: str, limit_per_minute: int) -> None:
        if limit_per_minute <= 0:
            return
        now = time.monotonic()
        cutoff = now - 60.0
        composite = f"{bucket}:{key}"

        with self._lock:
            window = self._buckets[composite]
            while window and window[0] <= cutoff:
                window.popleft()
            if len(window) >= limit_per_minute:
                retry_after = int(60.0 - (now - window[0])) + 1
                raise RateLimitExceededError(retry_after)
            window.append(now)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter()
