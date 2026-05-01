import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.redis_session import SESSION_TTL, SessionManager

_IDENTITY = {
    "phone": "919876543210",
    "erpnext_name": "jane@school.edu",
    "full_name": "Jane Smith",
    "role": "Teacher",
}


@pytest.fixture
def mock_redis() -> AsyncMock:
    return AsyncMock()


@pytest.fixture
def manager(mock_redis: AsyncMock) -> SessionManager:
    with patch(
        "app.services.redis_session.aioredis.from_url",
        return_value=mock_redis,
    ):
        return SessionManager(redis_url="redis://localhost:6379/0")


# ------------------------------------------------------------------
# get_session
# ------------------------------------------------------------------


async def test_get_session_cache_hit(
    manager: SessionManager, mock_redis: AsyncMock
) -> None:
    mock_redis.get.return_value = json.dumps(_IDENTITY)

    result = await manager.get_session("919876543210")

    assert result is not None
    assert result["role"] == "Teacher"
    assert result["erpnext_name"] == "jane@school.edu"
    mock_redis.get.assert_called_once_with("identity:919876543210")


async def test_get_session_cache_miss(
    manager: SessionManager, mock_redis: AsyncMock
) -> None:
    mock_redis.get.return_value = None

    result = await manager.get_session("919876543210")

    assert result is None


# ------------------------------------------------------------------
# set_session
# ------------------------------------------------------------------


async def test_set_session_stores_with_ttl(
    manager: SessionManager, mock_redis: AsyncMock
) -> None:
    await manager.set_session("919876543210", _IDENTITY)

    mock_redis.setex.assert_called_once()
    call_args = mock_redis.setex.call_args

    assert call_args[0][0] == "identity:919876543210"
    assert call_args[0][1] == SESSION_TTL
    stored = json.loads(call_args[0][2])
    assert stored["role"] == "Teacher"


# ------------------------------------------------------------------
# clear_session
# ------------------------------------------------------------------


async def test_clear_session_deletes_key(
    manager: SessionManager, mock_redis: AsyncMock
) -> None:
    await manager.clear_session("919876543210")

    mock_redis.delete.assert_called_once_with("identity:919876543210")


# ------------------------------------------------------------------
# Key namespacing — phone never appears in log output
# (verified by checking the key prefix, not the raw phone)
# ------------------------------------------------------------------


def test_session_key_uses_identity_prefix(manager: SessionManager) -> None:
    key = manager._key("919876543210")
    assert key.startswith("identity:")
    assert "rate:" not in key
    assert "session:" not in key
