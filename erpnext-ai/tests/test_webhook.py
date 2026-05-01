import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app

VALID_TOKEN = "test-webhook-token"
AUTH_HEADER = {"x-wati-token": VALID_TOKEN}


@pytest.fixture
def wati_payloads() -> dict:
    with open("tests/fixtures/wati_payloads.json") as f:
        return json.load(f)


# ── Health ──────────────────────────────────────────────────────────────────


async def test_health() -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


# ── Spec requirement 1: valid signature → 200 + task enqueued ───────────────


@patch("app.api.webhook.process_message")
async def test_valid_signature_text_queued(
    mock_task: MagicMock, wati_payloads: dict
) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/webhook/wati",
            json=wati_payloads["teacher_text"],
            headers=AUTH_HEADER,
        )

    assert response.status_code == 200
    assert response.json() == {"status": "queued"}
    mock_task.delay.assert_called_once_with(
        phone="919876543210",
        message_type="text",
        text="Show me attendance for MATH-101 today",
        media_url=None,
    )


@patch("app.api.webhook.transcribe_audio", new_callable=AsyncMock)
@patch("app.api.webhook.process_message")
async def test_valid_signature_audio_queued(
    mock_task: MagicMock,
    mock_transcribe: AsyncMock,
    wati_payloads: dict,
) -> None:
    """Audio message: transcription stub fires, placeholder text sent to task."""
    mock_transcribe.side_effect = NotImplementedError()

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/webhook/wati",
            json=wati_payloads["student_audio"],
            headers=AUTH_HEADER,
        )

    assert response.status_code == 200
    assert response.json() == {"status": "queued"}
    mock_transcribe.assert_called_once_with("https://example.com/audio/xyz789.ogg")

    call_kwargs = mock_task.delay.call_args.kwargs
    assert call_kwargs["phone"] == "919123456789"
    assert call_kwargs["message_type"] == "audio"
    assert "[voice message" in (call_kwargs["text"] or "")


# ── Spec requirement 2: invalid signature → 403 ─────────────────────────────


async def test_invalid_signature_wrong_token_403(wati_payloads: dict) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/webhook/wati",
            json=wati_payloads["teacher_text"],
            headers={"x-wati-token": "totally-wrong-token"},
        )
    assert response.status_code == 403


async def test_invalid_signature_missing_token_403(wati_payloads: dict) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/webhook/wati",
            json=wati_payloads["teacher_text"],
        )
    assert response.status_code == 403


# ── Spec requirement 3: malformed payload → 422 ─────────────────────────────


async def test_malformed_missing_waid_422(wati_payloads: dict) -> None:
    """Payload passes isIncoming check but missing waId → validation fails."""
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/webhook/wati",
            json=wati_payloads["missing_waid"],
            headers=AUTH_HEADER,
        )
    assert response.status_code == 422


async def test_malformed_no_content_type_422() -> None:
    """Payload has waId but no text/audio/image content → cannot determine type."""
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/webhook/wati",
            json={"type": "message", "isIncoming": True, "waId": "919876543210"},
            headers=AUTH_HEADER,
        )
    assert response.status_code == 422


# ── Ignored message types ────────────────────────────────────────────────────


@patch("app.api.webhook.process_message")
async def test_outgoing_message_ignored(
    mock_task: MagicMock, wati_payloads: dict
) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post(
            "/webhook/wati",
            json=wati_payloads["outgoing_message"],
            headers=AUTH_HEADER,
        )
    assert response.status_code == 200
    assert response.json() == {"status": "ignored"}
    mock_task.delay.assert_not_called()
