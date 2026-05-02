from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.middleware.auth import UserContext


class ConversationMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


class AgentContext(BaseModel):
    user_context: UserContext
    conversation_history: list[ConversationMessage] = Field(default_factory=list)
    current_intent: str | None = None


class AgentResponse(BaseModel):
    reply_text: str
    action_taken: str
    data_retrieved: dict[str, Any] | None = None
