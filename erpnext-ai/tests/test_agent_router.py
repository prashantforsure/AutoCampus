from app.agents.router import TOOL_REGISTRY, route_message
from app.middleware.auth import UserContext
from app.tools import admin, student, teacher


# ------------------------------------------------------------------
# TOOL_REGISTRY structure
# ------------------------------------------------------------------


def test_tool_registry_completeness() -> None:
    assert "Teacher" in TOOL_REGISTRY
    assert "Student" in TOOL_REGISTRY
    assert "Admin" in TOOL_REGISTRY


def test_tool_registry_teacher_tools() -> None:
    assert TOOL_REGISTRY["Teacher"] is teacher.TOOLS
    assert len(teacher.TOOLS) >= 3


def test_tool_registry_student_tools() -> None:
    assert TOOL_REGISTRY["Student"] is student.TOOLS
    assert len(student.TOOLS) >= 4


def test_tool_registry_admin_tools() -> None:
    assert TOOL_REGISTRY["Admin"] is admin.TOOLS
    assert len(admin.TOOLS) >= 3


# ------------------------------------------------------------------
# route_message
# ------------------------------------------------------------------


async def test_route_message_teacher_role() -> None:
    user_ctx = UserContext(
        phone="919876543210",
        erpnext_name="jane@school.edu",
        full_name="Jane Smith",
        role="Teacher",
    )
    # route_message is a stub — it should complete without raising
    await route_message(
        phone="919876543210",
        text="Show attendance for MATH-101",
        user_ctx=user_ctx,
    )


async def test_route_message_student_role() -> None:
    user_ctx = UserContext(
        phone="919876543211",
        erpnext_name="stu001@school.edu",
        full_name="Arjun Patel",
        role="Student",
    )
    await route_message(
        phone="919876543211",
        text="What are my marks?",
        user_ctx=user_ctx,
    )


async def test_route_message_unknown_role_uses_empty_tools() -> None:
    user_ctx = UserContext(phone="919876543212", role="Unknown")
    # Unknown role → empty tool list → should not raise
    await route_message(
        phone="919876543212",
        text="Hello",
        user_ctx=user_ctx,
    )


async def test_route_message_admin_role() -> None:
    user_ctx = UserContext(
        phone="919000000001",
        erpnext_name="admin@school.edu",
        full_name="Admin User",
        role="Admin",
    )
    await route_message(
        phone="919000000001",
        text="How many students are enrolled?",
        user_ctx=user_ctx,
    )
