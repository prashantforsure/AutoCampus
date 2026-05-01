from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class UserRole(StrEnum):
    TEACHER = "teacher"
    STUDENT = "student"
    ADMIN = "admin"
    UNKNOWN = "unknown"


class ConversationState(BaseModel):
    phone: str
    role: UserRole = UserRole.UNKNOWN
    erpnext_user_id: str | None = None
    context: dict[str, Any] = Field(default_factory=dict)
    last_active: datetime = Field(default_factory=datetime.utcnow)
    message_count: int = 0
