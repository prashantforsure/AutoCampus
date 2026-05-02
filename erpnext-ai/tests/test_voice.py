from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import openai
import pytest
import respx

from app.services.voice import VoiceTranscriptionService, transcribe_audio

AUDIO_URL = "https://wati.example.com/media/audio_abc123.ogg"
AUDIO_BYTES = b"OGG_FAKE_AUDIO_DATA"
TRANSCRIBED_TEXT = "What is my attendance this month?"


def _make_service(openai_key: str = "test-openai-key") -> VoiceTranscriptionService:
    svc = VoiceTranscriptionService()
    svc._openai_key = openai_key
    return svc


def _mock_whisper_response(text: str) -> MagicMock:
    mock_transcript = MagicMock()
    mock_transcript.text = text
    return mock_transcript


# ── Successful transcription ────────────────────────────────────────────────


@respx.mock
@patch("app.services.voice.openai.AsyncOpenAI")
async def test_transcribe_success(mock_openai_cls: MagicMock) -> None:
    respx.get(AUDIO_URL).mock(
        return_value=httpx.Response(
            200,
            content=AUDIO_BYTES,
            headers={"content-type": "audio/ogg"},
        )
    )
    mock_client = AsyncMock()
    mock_openai_cls.return_value = mock_client
    mock_client.audio.transcriptions.create = AsyncMock(
        return_value=_mock_whisper_response(TRANSCRIBED_TEXT)
    )

    svc = _make_service()
    result = await svc.transcribe(AUDIO_URL)

    assert result == TRANSCRIBED_TEXT
    mock_client.audio.transcriptions.create.assert_called_once()
    call_kwargs = mock_client.audio.transcriptions.create.call_args.kwargs
    assert call_kwargs["model"] == "whisper-1"
    filename, data, mime = call_kwargs["file"]
    assert filename == "audio.ogg"
    assert data == AUDIO_BYTES
    assert mime == "audio/ogg"


@respx.mock
@patch("app.services.voice.openai.AsyncOpenAI")
async def test_transcribe_audio_convenience_wrapper(mock_openai_cls: MagicMock) -> None:
    """Module-level transcribe_audio() delegates to VoiceTranscriptionService."""
    respx.get(AUDIO_URL).mock(
        return_value=httpx.Response(
            200,
            content=AUDIO_BYTES,
            headers={"content-type": "audio/ogg"},
        )
    )
    mock_client = AsyncMock()
    mock_openai_cls.return_value = mock_client
    mock_client.audio.transcriptions.create = AsyncMock(
        return_value=_mock_whisper_response(TRANSCRIBED_TEXT)
    )

    result = await transcribe_audio(AUDIO_URL)
    assert result == TRANSCRIBED_TEXT


# ── Download failures ───────────────────────────────────────────────────────


@respx.mock
async def test_download_timeout_raises() -> None:
    respx.get(AUDIO_URL).mock(side_effect=httpx.TimeoutException("timed out"))

    svc = _make_service()
    with pytest.raises(httpx.TimeoutException):
        await svc.transcribe(AUDIO_URL)


@respx.mock
async def test_download_http_error_raises() -> None:
    respx.get(AUDIO_URL).mock(
        return_value=httpx.Response(403, content=b"Forbidden")
    )

    svc = _make_service()
    with pytest.raises(httpx.HTTPStatusError):
        await svc.transcribe(AUDIO_URL)


# ── Unsupported audio format ────────────────────────────────────────────────


@respx.mock
async def test_unsupported_format_raises() -> None:
    respx.get(AUDIO_URL).mock(
        return_value=httpx.Response(
            200,
            content=b"FAKE",
            headers={"content-type": "video/mp4"},
        )
    )

    svc = _make_service()
    with pytest.raises(ValueError, match="Unsupported audio format"):
        await svc.transcribe(AUDIO_URL)


# ── Empty transcription ─────────────────────────────────────────────────────


@respx.mock
@patch("app.services.voice.openai.AsyncOpenAI")
async def test_empty_transcription_raises(mock_openai_cls: MagicMock) -> None:
    respx.get(AUDIO_URL).mock(
        return_value=httpx.Response(
            200,
            content=AUDIO_BYTES,
            headers={"content-type": "audio/ogg"},
        )
    )
    mock_client = AsyncMock()
    mock_openai_cls.return_value = mock_client
    mock_client.audio.transcriptions.create = AsyncMock(
        return_value=_mock_whisper_response("   ")
    )

    svc = _make_service()
    with pytest.raises(ValueError, match="empty transcription"):
        await svc.transcribe(AUDIO_URL)


# ── Missing OpenAI key ──────────────────────────────────────────────────────


@respx.mock
async def test_missing_openai_key_raises() -> None:
    respx.get(AUDIO_URL).mock(
        return_value=httpx.Response(
            200,
            content=AUDIO_BYTES,
            headers={"content-type": "audio/ogg"},
        )
    )

    svc = _make_service(openai_key="")
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        await svc.transcribe(AUDIO_URL)


# ── Whisper API error ───────────────────────────────────────────────────────


@respx.mock
@patch("app.services.voice.openai.AsyncOpenAI")
async def test_whisper_api_error_raises(mock_openai_cls: MagicMock) -> None:
    respx.get(AUDIO_URL).mock(
        return_value=httpx.Response(
            200,
            content=AUDIO_BYTES,
            headers={"content-type": "audio/ogg"},
        )
    )
    mock_client = AsyncMock()
    mock_openai_cls.return_value = mock_client
    mock_client.audio.transcriptions.create = AsyncMock(
        side_effect=openai.APIError("quota exceeded", request=MagicMock(), body=None)
    )

    svc = _make_service()
    with pytest.raises(openai.OpenAIError):
        await svc.transcribe(AUDIO_URL)
