import hmac
import logging
from typing import Any

import httpx
from fastapi import Request

from app.config import settings

logger = logging.getLogger(__name__)

_TIMEOUT = httpx.Timeout(10.0)


def verify_wati_signature(request: Request) -> bool:
    """Return True if the request carries the valid WATI shared-secret token.

    Uses constant-time comparison to prevent timing-based token guessing.
    WATI delivers the token in the ``x-wati-token`` header on every webhook.
    """
    token = request.headers.get("x-wati-token", "")
    if not token:
        return False
    return hmac.compare_digest(token, settings.secret_webhook_token)


class WATIClient:
    def __init__(self) -> None:
        self._base_url = settings.wati_api_endpoint.rstrip("/")
        self._headers = {
            "Authorization": f"Bearer {settings.wati_api_token}",
            "Content-Type": "application/json",
        }

    async def send_message(self, phone: str, text: str) -> dict[str, Any]:
        """Send a plain-text session message to a WhatsApp number."""
        url = f"{self._base_url}/api/v1/sendSessionMessage/{phone}"
        try:
            async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
                response = await client.post(
                    url,
                    headers=self._headers,
                    json={"messageText": text},
                )
                response.raise_for_status()
                return response.json()
        except httpx.TimeoutException:
            logger.error("wati_send_timeout")
            raise
        except httpx.HTTPStatusError as exc:
            logger.error("wati_send_error", extra={"status": exc.response.status_code})
            raise

    async def send_template(
        self,
        phone: str,
        template_name: str,
        params: list[str],
    ) -> dict[str, Any]:
        """Send a pre-approved WhatsApp template message.

        ``params`` is a list of positional parameter values that WATI maps to
        ``{{1}}``, ``{{2}}``, … placeholders in the template body.
        """
        url = f"{self._base_url}/api/v1/sendTemplateMessage"
        payload = {
            "whatsappNumber": phone,
            "template_name": template_name,
            # WATI expects each parameter as {"text": value}
            "parameters": [{"text": p} for p in params],
        }
        try:
            async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
                response = await client.post(
                    url, headers=self._headers, json=payload
                )
                response.raise_for_status()
                return response.json()
        except httpx.TimeoutException:
            logger.error("wati_template_timeout")
            raise
        except httpx.HTTPStatusError as exc:
            logger.error(
                "wati_template_error",
                extra={"status": exc.response.status_code},
            )
            raise
