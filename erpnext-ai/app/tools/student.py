import logging
from typing import Any

from app.services.erpnext import ERPNextClient

logger = logging.getLogger(__name__)


async def get_my_attendance(student_id: str) -> dict[str, Any]:
    """Fetch a student's own attendance records across all courses."""
    client = ERPNextClient()
    # TODO: verify endpoint
    return await client.get(
        "/api/resource/Student Attendance",
        params={"filters": f'[["student","{student_id}"]]'},
    )


async def get_my_marks(student_id: str) -> dict[str, Any]:
    """Fetch a student's assessment results."""
    client = ERPNextClient()
    # TODO: verify endpoint
    return await client.get(
        "/api/resource/Assessment Result",
        params={"filters": f'[["student","{student_id}"]]'},
    )


async def get_fee_status(student_id: str) -> dict[str, Any]:
    """Fetch a student's outstanding fee balance and due dates."""
    client = ERPNextClient()
    # TODO: verify endpoint
    return await client.get(
        "/api/resource/Fees",
        params={"filters": f'[["student","{student_id}"]]'},
    )


async def get_timetable(student_id: str) -> dict[str, Any]:
    """Fetch the timetable for a student's enrolled student groups."""
    client = ERPNextClient()
    # TODO: verify endpoint
    return await client.get(
        "/api/resource/Student Group",
        params={"filters": f'[["student","{student_id}"]]'},
    )


# Register all tools here and mirror into app/agents/router.py TOOL_REGISTRY
TOOLS = [get_my_attendance, get_my_marks, get_fee_status, get_timetable]
