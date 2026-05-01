import json
import logging
from typing import Any

import redis.asyncio as aioredis

from app.config import settings

logger = logging.getLogger(__name__)

SESSION_TTL = 1800  # 30 minutes — identity cache lifetime


class SessionManager:
    """Caches resolved user identity in Redis to avoid repeated ERPNext lookups.

    Keys use the prefix ``identity:`` to avoid colliding with rate-limit and
    other Redis namespaces.  Raw phone numbers appear only as Redis key
    suffixes (never in log messages).
    """

    def __init__(self, redis_url: str | None = None) -> None:
        self._redis: aioredis.Redis = aioredis.from_url(
            redis_url or settings.redis_url,
            decode_responses=True,
        )

    def _key(self, phone: str) -> str:
        return f"identity:{phone}"

    async def get_session(self, phone: str) -> dict[str, Any] | None:
        """Return cached identity dict or None on cache miss."""
        raw = await self._redis.get(self._key(phone))
        if raw is None:
            return None
        return json.loads(raw)

    async def set_session(self, phone: str, data: dict[str, Any]) -> None:
        """Persist identity dict with a 30-minute TTL."""
        await self._redis.setex(
            self._key(phone),
            SESSION_TTL,
            json.dumps(data),
        )

    async def clear_session(self, phone: str) -> None:
        """Remove cached identity (logout / admin reset)."""
        await self._redis.delete(self._key(phone))
