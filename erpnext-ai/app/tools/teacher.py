import logging
from typing import Any

from app.services.erpnext import ERPNextClient

logger = logging.getLogger(__name__)


async def get_student_attendance(course_name: str, date: str) -> dict[str, Any]:
    """Fetch attendance records for a course on a given date."""
    client = ERPNextClient()
    # TODO: verify endpoint
    return await client.get(
        "/api/resource/Student Attendance",
        params={"filters": f'[["course","{course_name}"],["date","{date}"]]'},
    )


async def get_course_schedule(teacher_id: str) -> dict[str, Any]:
    """Fetch the timetable for a teacher's assigned courses."""
    client = ERPNextClient()
    # TODO: verify endpoint
    return await client.get(
        "/api/resource/Course Schedule",
        params={"filters": f'[["instructor","{teacher_id}"]]'},
    )


async def submit_marks(
    student_id: str,
    course_name: str,
    assessment_name: str,
    score: float,
) -> dict[str, Any]:
    """Submit an assessment score for a student."""
    client = ERPNextClient()
    # TODO: verify endpoint
    return await client.post(
        "/api/resource/Assessment Result",
        json={
            "student": student_id,
            "course": course_name,
            "assessment_plan": assessment_name,
            "total_score": score,
        },
    )


# Register all tools here and mirror into app/agents/router.py TOOL_REGISTRY
TOOLS = [get_student_attendance, get_course_schedule, submit_marks]
