import logging
from typing import Any, Literal

import httpx

from app.config import settings

logger = logging.getLogger(__name__)

_TIMEOUT = httpx.Timeout(10.0)

# Public so auth.py and tests can import it without accessing a private symbol.
ROLE_MAP: dict[str, str] = {
    "Teacher": "Teacher",
    "Instructor": "Teacher",   # common ERPNext alias
    "Student": "Student",
    "System Manager": "Admin",
    "Administrator": "Admin",
}

AppRole = Literal["Teacher", "Student", "Admin", "Unknown"]


def resolve_role(roles: list[str]) -> AppRole:
    """Map a list of ERPNext role names to the first matching AppRole."""
    for role in roles:
        if role in ROLE_MAP:
            return ROLE_MAP[role]  # type: ignore[return-value]
    return "Unknown"


class ERPNextError(Exception):
    """Raised when ERPNext returns a 4xx or 5xx HTTP response."""

    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        self.message = message
        super().__init__(f"ERPNext {status_code}: {message}")


class ERPNextClient:
    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        api_secret: str | None = None,
    ) -> None:
        # Explicit args take priority; fall back to settings so callers in
        # tools/ can use ERPNextClient() with zero arguments.
        self._base_url = (base_url or settings.erpnext_base_url).rstrip("/")
        _key = api_key or settings.erpnext_api_key
        _secret = api_secret or settings.erpnext_api_secret
        self._headers = {
            "Authorization": f"token {_key}:{_secret}",
            "Content-Type": "application/json",
        }

    # ------------------------------------------------------------------
    # Low-level HTTP helpers
    # ------------------------------------------------------------------

    async def get(
        self,
        path: str,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        url = f"{self._base_url}{path}"
        try:
            async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
                response = await client.get(url, headers=self._headers, params=params)
                response.raise_for_status()
                return response.json()
        except httpx.TimeoutException:
            logger.error("erpnext_timeout", extra={"path": path})
            raise
        except httpx.HTTPStatusError as exc:
            logger.error(
                "erpnext_http_error",
                extra={"path": path, "status": exc.response.status_code},
            )
            raise ERPNextError(
                status_code=exc.response.status_code,
                message=exc.response.text,
            ) from exc

    async def post(
        self,
        path: str,
        json: dict[str, Any],
    ) -> dict[str, Any]:
        url = f"{self._base_url}{path}"
        try:
            async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
                response = await client.post(url, headers=self._headers, json=json)
                response.raise_for_status()
                return response.json()
        except httpx.TimeoutException:
            logger.error("erpnext_timeout", extra={"path": path})
            raise
        except httpx.HTTPStatusError as exc:
            logger.error(
                "erpnext_http_error",
                extra={"path": path, "status": exc.response.status_code},
            )
            raise ERPNextError(
                status_code=exc.response.status_code,
                message=exc.response.text,
            ) from exc

    # ------------------------------------------------------------------
    # Domain methods
    # ------------------------------------------------------------------

    async def get_user_by_phone(self, phone: str) -> dict[str, Any] | None:
        """Look up an ERPNext User by mobile number.

        Returns {name, full_name, roles: list[str]} or None if not found.
        Roles are normalised from ERPNext child-table rows to plain strings.
        """
        # TODO: verify endpoint — roles as a list field behaves differently in
        # v14 (child table JSON) vs v15 (may return inline).
        data = await self.get(
            "/api/resource/User",
            params={
                "filters": f'[["mobile_no","=","{phone}"]]',
                "fields": '["name","full_name","roles"]',
            },
        )
        users: list[dict[str, Any]] = data.get("data", [])
        if not users:
            return None

        user = users[0]
        # ERPNext returns roles as child-table rows: [{"role": "Teacher"}, ...]
        # Normalise to plain strings for the rest of the app.
        raw_roles = user.get("roles", [])
        if raw_roles and isinstance(raw_roles[0], dict):
            user["roles"] = [r.get("role", "") for r in raw_roles if r.get("role")]
        return user

    async def get_role(self, phone: str) -> AppRole:
        """Resolve a phone number to an AppRole via a single ERPNext lookup."""
        user = await self.get_user_by_phone(phone)
        if user is None:
            return "Unknown"
        return resolve_role(user.get("roles", []))
