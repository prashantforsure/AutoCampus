import logging

logger = logging.getLogger(__name__)


async def transcribe_audio(audio_url: str) -> str:
    """Transcribe a WhatsApp voice note URL to text.

    Stub — implement with Whisper or a cloud STT provider in a future phase.
    """
    logger.info("voice_transcription_called")
    raise NotImplementedError("Voice transcription not yet implemented")
