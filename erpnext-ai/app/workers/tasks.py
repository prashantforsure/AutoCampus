import logging

from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="erpnext_ai.process_message", bind=True, max_retries=3)
def process_message(
    self,  # noqa: ANN001 — Celery bind injects self
    phone: str,
    message_type: str,
    text: str | None = None,
    media_url: str | None = None,
) -> None:
    """Process a parsed inbound WhatsApp message.

    Runs in the Celery worker process (sync context).
    Phase 4 will add: rate-limit check, user resolution, agent invocation,
    and WATI reply dispatch.
    """
    logger.info(
        "process_message_received",
        extra={"message_type": message_type},
        # phone intentionally omitted — no PII in logs
    )
    # TODO: Phase 4 — resolve user, invoke agent, send WATI reply
