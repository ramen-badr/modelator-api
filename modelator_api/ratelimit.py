"""Ограничение частоты попыток входа и регистрации. Состояние живёт в памяти процесса."""

import math
import time
from collections import deque
from threading import Lock

from fastapi import Request

from modelator_api.api.errors import ApiError, Code


class RateLimiter:
    """Скользящее окно: не более limit обращений к одному ключу за window секунд."""

    def __init__(self, limit: int, window_seconds: float) -> None:
        self._limit = limit
        self._window = window_seconds
        self._hits: dict[str, deque[float]] = {}
        self._lock = Lock()

    def retry_after(self, key: str) -> int:
        """0, если обращение разрешено, иначе число секунд до следующей попытки."""
        now = time.monotonic()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and hits[0] <= now - self._window:
                hits.popleft()
            if len(hits) >= self._limit:
                return max(1, math.ceil(hits[0] + self._window - now))
            hits.append(now)
            self._drop_stale(now)
            return 0

    def _drop_stale(self, now: float) -> None:
        """Не даёт таблице расти без предела: устаревшие ключи удаляются."""
        if len(self._hits) < 10_000:
            return
        for key, hits in list(self._hits.items()):
            if not hits or hits[-1] <= now - self._window:
                del self._hits[key]


def check_rate_limit(request: Request, action: str) -> None:
    """Бросает 429, когда с одного адреса слишком много попыток."""
    limiter: RateLimiter = request.app.state.limiter
    address = request.client.host if request.client else "unknown"
    retry_after = limiter.retry_after(f"{action}:{address}")
    if retry_after:
        raise ApiError(429, Code.RATE_LIMITED, headers={"Retry-After": str(retry_after)})
