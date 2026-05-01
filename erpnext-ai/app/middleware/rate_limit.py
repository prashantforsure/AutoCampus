import logging
import time
import uuid

import redis.asyncio as aioredis
from fastapi import HTTPException, status

from app.config import settings

logger = logging.getLogger(__name__)

STANDARD_LIMIT = 30    # messages per minute — normal operation
EXAM_WINDOW_LIMIT = 5  # messages per minute — exam result release period
WINDOW_SECONDS = 60
EXAM_WINDOW_KEY = "rate:exam_window"  # presence of this key activates exam mode

_MSG_STANDARD = (
    "You are sending messages too quickly. Please wait a moment and try again."
)
_MSG_EXAM = (
    "Results are being released and the system is busy. "
    "Please wait a minute and try again."
)


class RateLimiter:
    """Sliding-window rate limiter with dual limits for exam result windows.

    Uses a Redis sorted set (one per phone) where each member is a unique
    timestamp token and the score is the Unix timestamp.  Expired entries are
    pruned on every request, keeping the set size proportional to traffic.

    Limits:
    - Standard mode  : 30 messages / 60 s
    - Exam window    : 5  messages / 60 s (activated via ``set_exam_window``)
    """

    def __init__(self, redis_url: str | None = None) -> None:
        self._redis: aioredis.Redis = aioredis.from_url(
            redis_url or settings.redis_url,
            decode_responses=True,
        )

    async def _active_limit(self) -> int:
        in_exam_window = await self._redis.exists(EXAM_WINDOW_KEY)
        return EXAM_WINDOW_LIMIT if in_exam_window else STANDARD_LIMIT

    async def check(self, phone: str) -> None:
        """Enforce the rate limit for a phone number.

        Raises HTTP 429 with a WhatsApp-friendly message on breach.
        Phone is never logged to comply with the no-PII rule.
        """
        limit = await self._active_limit()
        key = f"rate:{phone}"
        now = int(time.time())
        window_start = now - WINDOW_SECONDS

        # Each member is unique even within the same second.
        member = f"{now}:{uuid.uuid4().hex}"

        pipe = self._redis.pipeline()
        pipe.zremrangebyscore(key, 0, window_start)   # evict stale entries
        pipe.zadd(key, {member: now})                  # record this request
        pipe.zcard(key)                                # count within window
        pipe.expire(key, WINDOW_SECONDS)               # auto-expire the key
        results = await pipe.execute()

        count: int = results[2]
        if count > limit:
            logger.warning("rate_limit_exceeded", extra={"limit": limit})
            detail = _MSG_EXAM if limit == EXAM_WINDOW_LIMIT else _MSG_STANDARD
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=detail,
            )

    async def set_exam_window(self, ttl_seconds: int = 3600) -> None:
        """Activate exam result release mode (lowers rate limit to 5/min).

        The flag expires automatically after ``ttl_seconds`` so admins do not
        need to remember to clear it manually.
        """
        await self._redis.setex(EXAM_WINDOW_KEY, ttl_seconds, "1")
        logger.info("exam_window_activated", extra={"ttl_seconds": ttl_seconds})

    async def clear_exam_window(self) -> None:
        """Deactivate exam result release mode immediately."""
        await self._redis.delete(EXAM_WINDOW_KEY)
        logger.info("exam_window_cleared")


# Module-level singleton — import and call rate_limiter.check(phone) directly.
rate_limiter = RateLimiter()
