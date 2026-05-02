import asyncio
import logging

from app.workers.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="erpnext_ai.process_message", bind=True, max_retries=3)
def process_message(
    self,  # noqa: ANN001 — Celery bind injects self
    phone: str,
    message_type: str,
    text: str | None = None,
) -> None:
    """Dequeue a parsed inbound WhatsApp message and run the full agent pipeline."""
    try:
        asyncio.run(_handle(phone, message_type, text))
    except Exception as exc:
        logger.error(
            "process_message_failed",
            extra={"error_type": type(exc).__name__},
        )
        raise self.retry(exc=exc, countdown=30) from exc


async def _handle(phone: str, message_type: str, text: str | None) -> None:
    # Imports are deferred to avoid circular-import issues at Celery worker startup.
    from app.agents.router import run_agent
    from app.agents.state import AgentContext, ConversationMessage
    from app.middleware.auth import resolve_user
    from app.services.redis_session import SessionManager
    from app.services.wati import WATIClient

    # 1. Resolve user identity (Redis-cached; falls back to ERPNext).
    user_ctx = await resolve_user(phone)

    # 2. Load conversation history stored under a separate Redis key.
    session = SessionManager()
    history_data = await session.get_session(f"hist:{phone}")
    history: list[ConversationMessage] = []
    if history_data and isinstance(history_data.get("messages"), list):
        history = [
            ConversationMessage.model_validate(m)
            for m in history_data["messages"]
        ]

    # 3. Build agent context.
    context = AgentContext(user_context=user_ctx, conversation_history=history)

    # 4. Run agent — use placeholder text when message has no transcribed body.
    effective_text = text or f"[{message_type} message received]"
    response = await run_agent(context, effective_text)

    # 5. Persist updated history (capped at last 10 messages).
    context.conversation_history.append(
        ConversationMessage(role="user", content=effective_text)
    )
    context.conversation_history.append(
        ConversationMessage(role="assistant", content=response.reply_text)
    )
    trimmed = context.conversation_history[-10:]
    await session.set_session(
        f"hist:{phone}",
        {"messages": [m.model_dump(mode="json") for m in trimmed]},
    )

    # 6. Send WATI reply.
    wati = WATIClient()
    await wati.send_message(phone=phone, text=response.reply_text)

    logger.info(
        "process_message_completed",
        extra={"role": user_ctx.role, "action": response.action_taken},
    )
