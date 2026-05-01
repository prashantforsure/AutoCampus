import logging
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, ValidationError, model_validator

from app.services.voice import transcribe_audio
from app.services.wati import verify_wati_signature
from app.workers.tasks import process_message

logger = logging.getLogger(__name__)
router = APIRouter()


class IncomingMessage(BaseModel):
    """Normalised representation of an inbound WATI WhatsApp message.

    Constructed from the raw WATI payload via ``model_validator``.
    Supports text, audio, and image message types.
    """

    phone: str
    message_type: Literal["text", "audio", "image"]
    text_body: str | None = None
    media_url: str | None = None
    timestamp: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _parse_wati_payload(cls, data: Any) -> dict[str, Any]:
        if not isinstance(data, dict):
            raise ValueError("payload must be a JSON object")

        phone: str = data.get("waId", "")
        if not phone:
            raise ValueError("waId is required")

        timestamp: str | None = data.get("timestamp")
        text_data: dict = data.get("text") or {}
        audio_data: dict = data.get("audio") or {}
        image_data: dict = data.get("image") or {}

        if text_data.get("body"):
            return {
                "phone": phone,
                "message_type": "text",
                "text_body": text_data["body"],
                "timestamp": timestamp,
            }
        if audio_data:
            return {
                "phone": phone,
                "message_type": "audio",
                "media_url": audio_data.get("url"),
                "timestamp": timestamp,
            }
        if image_data:
            return {
                "phone": phone,
                "message_type": "image",
                "media_url": image_data.get("url"),
                "timestamp": timestamp,
            }
        raise ValueError(
            "Cannot determine message type: payload contains no text, audio, or image"
        )


@router.post("/wati")
async def wati_webhook(request: Request) -> dict[str, str]:
    # ── 1. Validate WATI signature ─────────────────────────────────────────
    if not verify_wati_signature(request):
        logger.warning("wati_signature_invalid")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid webhook signature",
        )

    # ── 2. Read raw body ────────────────────────────────────────────────────
    raw: dict[str, Any] = await request.json()

    # Ignore delivery receipts and outgoing messages silently
    if not raw.get("isIncoming", False):
        return {"status": "ignored"}

    # ── 3. Parse into IncomingMessage (raises 422 on failure) ───────────────
    try:
        msg = IncomingMessage.model_validate(raw)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=exc.errors(include_url=False),
        ) from exc

    # ── 4. Audio: attempt transcription stub ────────────────────────────────
    if msg.message_type == "audio" and msg.media_url:
        try:
            transcribed = await transcribe_audio(msg.media_url)
            msg = msg.model_copy(update={"text_body": transcribed})
        except NotImplementedError:
            # Transcription not yet implemented — use a placeholder so the
            # Celery task can still log and reply gracefully.
            msg = msg.model_copy(
                update={"text_body": "[voice message - transcription pending]"}
            )

    # ── 5. Enqueue Celery task and return immediately (non-blocking) ────────
    process_message.delay(
        phone=msg.phone,
        message_type=msg.message_type,
        text=msg.text_body,
        media_url=msg.media_url,
    )
    logger.info("message_enqueued", extra={"message_type": msg.message_type})
    return {"status": "queued"}
