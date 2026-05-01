import hmac
import logging
from typing import Literal

from fastapi import Header, HTTPException, status
from pydantic import BaseModel

from app.config import settings
from app.services.erpnext import ERPNextClient, resolve_role
from app.services.redis_session import SessionManager

logger = logging.getLogger(__name__)

AppRole = Literal["Teacher", "Student", "Admin", "Unknown"]


class UserContext(BaseModel):
    """Resolved identity for a WhatsApp user, cached in Redis."""

    phone: str
    erpnext_name: str | None = None
    full_name: str | None = None
    role: AppRole = "Unknown"


async def verify_webhook_token(
    x_wati_token: str | None = Header(default=None),
) -> None:
    """Validate the shared-secret token WATI sends on every webhook call.

    Uses constant-time comparison to prevent timing attacks.
    """
    if x_wati_token is None or not hmac.compare_digest(
        x_wati_token, settings.secret_webhook_token
    ):
        logger.warning("webhook_auth_failed")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing webhook token",
        )


async def resolve_user(phone: str) -> UserContext:
    """Resolve a WhatsApp phone number to a fully-populated UserContext.

    Cache strategy:
    - HIT  → deserialise from Redis, no ERPNext call.
    - MISS → call ERPNext, build UserContext, write back to Redis (30-min TTL).

    Callers should pass ``phone`` extracted from the WATI payload; it is never
    written to logs here to comply with the no-PII logging rule.
    """
    session = SessionManager()
    cached = await session.get_session(phone)
    if cached is not None:
        logger.info("user_identity_cache_hit")
        return UserContext.model_validate(cached)

    # Cache miss — hit ERPNext once and populate all fields together.
    client = ERPNextClient()
    user_data = await client.get_user_by_phone(phone)

    if user_data is None:
        ctx = UserContext(phone=phone, role="Unknown")
    else:
        role = resolve_role(user_data.get("roles", []))
        ctx = UserContext(
            phone=phone,
            erpnext_name=user_data.get("name"),
            full_name=user_data.get("full_name"),
            role=role,
        )

    await session.set_session(phone, ctx.model_dump())
    logger.info("user_identity_cache_miss", extra={"role": ctx.role})
    return ctx
