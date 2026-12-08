import time
from collections import defaultdict, deque
from threading import Lock
from typing import Deque, Dict
from fastapi import HTTPException, Request, status


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by scope and user/IP."""

    def __init__(self) -> None:
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: str, max_requests: int, window_seconds: int) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._buckets[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - q[0])))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Rate limit exceeded. Please retry in {retry_after} seconds.",
                    headers={"Retry-After": str(retry_after)},
                )
            q.append(now)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


rate_limiter = SlidingWindowRateLimiter()


def rate_limit_dependency(scope: str, max_requests: int = 30, window_seconds: int = 60):
    """FastAPI dependency factory enforcing per-IP/user rate limits."""

    async def _enforce(request: Request) -> None:
        client_host = request.client.host if request.client else "unknown"
        auth_header = request.headers.get("authorization", "")
        token_suffix = auth_header[-16:] if auth_header else client_host
        rate_limiter.check(f"{scope}:{token_suffix}", max_requests=max_requests, window_seconds=window_seconds)

    return _enforce
