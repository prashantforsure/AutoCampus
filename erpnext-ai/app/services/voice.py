import logging

import httpx
import openai

from app.config import settings

logger = logging.getLogger(__name__)

_DOWNLOAD_TIMEOUT = httpx.Timeout(30.0)

# Whisper accepts these MIME types; map to a filename extension for the upload tuple.
_MIME_TO_EXT: dict[str, str] = {
    "audio/ogg": ".ogg",
    "audio/mpeg": ".mp3",
    "audio/mp4": ".mp4",
    "audio/wav": ".wav",
    "audio/webm": ".webm",
    "audio/x-m4a": ".m4a",
    "audio/aac": ".aac",
}

_SUPPORTED_MIME_TYPES: frozenset[str] = frozenset(_MIME_TO_EXT)


class VoiceTranscriptionService:
    # Anthropic does not currently support audio input in the Messages API.
    # All transcription is routed to OpenAI Whisper (whisper-1).

    def __init__(self) -> None:
        self._wati_token: str = settings.wati_api_token
        self._openai_key: str = settings.openai_api_key

    async def transcribe(self, media_url: str) -> str:
        """Download a WATI voice note and return its transcription."""
        audio_bytes, mime_type = await self._download(media_url)
        return await self._whisper(audio_bytes, mime_type)

    async def _download(self, media_url: str) -> tuple[bytes, str]:
        try:
            async with httpx.AsyncClient(timeout=_DOWNLOAD_TIMEOUT) as client:
                response = await client.get(
                    media_url,
                    headers={"Authorization": f"Bearer {self._wati_token}"},
                )
                response.raise_for_status()
        except httpx.TimeoutException:
            logger.error("voice_download_timeout")
            raise
        except httpx.HTTPStatusError as exc:
            logger.error(
                "voice_download_error",
                extra={"status": exc.response.status_code},
            )
            raise

        content_type = (
            response.headers.get("content-type", "audio/ogg").split(";")[0].strip()
        )
        if content_type not in _SUPPORTED_MIME_TYPES:
            raise ValueError(f"Unsupported audio format: {content_type}")

        return response.content, content_type

    async def _whisper(self, audio_bytes: bytes, mime_type: str) -> str:
        if not self._openai_key:
            raise RuntimeError(
                "OPENAI_API_KEY is not configured; voice transcription unavailable"
            )

        ext = _MIME_TO_EXT.get(mime_type, ".ogg")
        client = openai.AsyncOpenAI(api_key=self._openai_key)
        try:
            transcript = await client.audio.transcriptions.create(
                model="whisper-1",
                file=(f"audio{ext}", audio_bytes, mime_type),
            )
        except openai.OpenAIError as exc:
            logger.error(
                "whisper_api_error",
                extra={"error_type": type(exc).__name__},
            )
            raise

        text = transcript.text.strip()
        if not text:
            raise ValueError("Whisper returned an empty transcription")

        return text


async def transcribe_audio(audio_url: str) -> str:
    """Module-level convenience wrapper used by the webhook handler."""
    return await VoiceTranscriptionService().transcribe(audio_url)
