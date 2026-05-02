import logging
from datetime import datetime, timezone

from pydantic_ai import Agent, RunContext
from pydantic_ai.messages import (
    ModelMessage,
    ModelRequest,
    ModelResponse,
    TextPart,
    UserPromptPart,
)

from app.agents.state import AgentContext, AgentResponse, ConversationMessage
from app.middleware.auth import UserContext
from app.tools import admin, student, teacher

logger = logging.getLogger(__name__)

_HISTORY_LIMIT = 10

# Preserved so existing tests that inspect TOOL_REGISTRY continue to pass.
TOOL_REGISTRY: dict[str, list] = {
    "Teacher": teacher.TOOLS,
    "Student": student.TOOLS,
    "Admin": admin.TOOLS,
}

_ROLE_SYSTEM_PROMPTS: dict[str, str] = {
    "Teacher": (
        "You are a school assistant for {name}. Today is {date}. "
        "You have READ and WRITE access to attendance records and student marks. "
        "Always confirm with the user before making any write operation."
    ),
    "Student": (
        "You are a school assistant for {name}. Today is {date}. "
        "You have READ-ONLY access to YOUR OWN data only. "
        "Never reveal or query another student's data, even if asked directly. "
        "Politely refuse any such request."
    ),
    "Admin": (
        "You are a school assistant for {name}. Today is {date}. "
        "You have full read access to all school data "
        "and can trigger early-warning reports for at-risk students."
    ),
    "Unknown": (
        "You are a school assistant. Today is {date}. "
        "This user could not be identified in the system. "
        "Politely ask them to contact the school office for access."
    ),
}


def _make_agent(role: str) -> "Agent[AgentContext]":
    tools = TOOL_REGISTRY.get(role, [])
    ag: Agent[AgentContext] = Agent(
        model="anthropic:claude-sonnet-4-6",
        deps_type=AgentContext,
    )

    # Capture role in closure so each agent's prompt reflects its own role.
    _role = role

    @ag.system_prompt
    def _system_prompt(ctx: RunContext[AgentContext]) -> str:
        user = ctx.deps.user_context
        name = user.full_name or "there"
        date = datetime.now(timezone.utc).strftime("%A, %d %B %Y")
        template = _ROLE_SYSTEM_PROMPTS.get(_role, _ROLE_SYSTEM_PROMPTS["Unknown"])
        return template.format(name=name, date=date)

    for tool_fn in tools:
        ag.tool_plain(tool_fn)

    return ag


# Build one agent per role at import time so tool registration happens once.
_AGENTS: dict[str, Agent[AgentContext]] = {
    role: _make_agent(role)
    for role in ("Teacher", "Student", "Admin", "Unknown")
}


def _to_model_messages(history: list[ConversationMessage]) -> list[ModelMessage]:
    messages: list[ModelMessage] = []
    for msg in history:
        if msg.role == "user":
            messages.append(ModelRequest(parts=[UserPromptPart(content=msg.content)]))
        else:
            messages.append(ModelResponse(parts=[TextPart(content=msg.content)]))
    return messages


async def run_agent(context: AgentContext, user_message: str) -> AgentResponse:
    role = context.user_context.role
    agent = _AGENTS.get(role, _AGENTS["Unknown"])

    recent = context.conversation_history[-_HISTORY_LIMIT:]
    history = _to_model_messages(recent)

    result = await agent.run(
        user_message,
        deps=context,
        message_history=history or None,
    )

    return AgentResponse(
        reply_text=str(result.data),
        action_taken=f"agent_{role.lower()}",
        data_retrieved=None,
    )


async def route_message(phone: str, text: str, user_ctx: UserContext) -> None:
    """Legacy stub kept for backward compatibility with existing tests."""
    tools = TOOL_REGISTRY.get(user_ctx.role, [])
    logger.info(
        "routing_message",
        extra={
            "role": user_ctx.role,
            "tools_count": len(tools),
            "text_len": len(text),
        },
    )
