import logging

from app.middleware.auth import UserContext
from app.tools import admin, student, teacher

logger = logging.getLogger(__name__)

# Keys are AppRole strings (PascalCase, matching ERPNext role names).
# Add new tools here immediately after registering them in their tools module.
TOOL_REGISTRY: dict[str, list] = {
    "Teacher": teacher.TOOLS,
    "Student": student.TOOLS,
    "Admin": admin.TOOLS,
}


async def route_message(phone: str, text: str, user_ctx: UserContext) -> None:
    # phone is the WATI reply address — used by the agent in Phase 3.
    tools = TOOL_REGISTRY.get(user_ctx.role, [])
    logger.info(
        "routing_message",
        extra={"role": user_ctx.role, "tools_count": len(tools), "text_len": len(text)},
    )

    # TODO: pass phone, text, tools, user_ctx to PydanticAI agent (Phase 3)
