import logging
from typing import Any

from app.services.erpnext import ERPNextClient

logger = logging.getLogger(__name__)

_VALID_STATUSES = frozenset({"Present", "Absent", "Late"})


async def mark_attendance(
    student_group: str,
    date: str,
    attendance: dict[str, str] | None = None,
    full_present: bool = False,
    exceptions: list[str] | None = None,
) -> str:
    """Mark attendance for every student in a group on a given date.

    attendance maps student_id → "Present" | "Absent" | "Late".
    When full_present=True the student list is fetched automatically and all
    students are marked Present except those in exceptions (marked Absent).
    Handles partial failures: reports which students succeeded and which failed.
    Returns a human-readable summary string.
    """
    client = ERPNextClient()

    if full_present:
        students = await get_student_list(student_group)
        exc_set = set(exceptions or [])
        attendance = {
            s["student"]: ("Absent" if s["student"] in exc_set else "Present")
            for s in students
        }

    if not attendance:
        return "No attendance records to submit."

    succeeded: list[str] = []
    failed: list[str] = []

    for student_id, status in attendance.items():
        if status not in _VALID_STATUSES:
            failed.append(f"{student_id} (invalid status: {status})")
            continue
        try:
            await client.post(
                "/api/resource/Student Attendance",
                json={
                    "student": student_id,
                    "student_group": student_group,
                    "date": date,
                    "status": status,
                },
            )
            succeeded.append(student_id)
        except Exception as exc:
            logger.error(
                "mark_attendance_failed",
                extra={"student_group": student_group, "error_type": type(exc).__name__},
            )
            failed.append(student_id)

    parts = [f"{len(succeeded)} student(s) marked successfully."]
    if failed:
        parts.append(f"{len(failed)} failed: {', '.join(failed)}.")
    return " ".join(parts)


async def get_student_list(student_group: str) -> list[dict[str, Any]]:
    """Fetch the list of students enrolled in a student group.

    Returns a list of dicts with at least {student, student_name} keys.
    """
    client = ERPNextClient()
    # TODO: verify endpoint — student child-table field name may differ across ERPNext versions
    data = await client.get(
        "/api/resource/Student Group",
        params={
            "filters": f'[["name","=","{student_group}"]]',
            "fields": '["name","students"]',
        },
    )
    groups: list[dict[str, Any]] = data.get("data", [])
    return groups[0].get("students", []) if groups else []


async def submit_marks(
    assessment_plan: str,
    student: str,
    marks: float,
    remarks: str = "",
) -> str:
    """Submit assessment marks for a student against an assessment plan.

    Posts an Assessment Result document and returns a confirmation string.
    """
    client = ERPNextClient()
    # TODO: verify endpoint — additional required fields (e.g. grading_scale) may vary
    result = await client.post(
        "/api/resource/Assessment Result",
        json={
            "assessment_plan": assessment_plan,
            "student": student,
            "total_score": marks,
            "remarks": remarks,
        },
    )
    doc = result.get("data", {})
    return f"Marks submitted: {doc.get('name', 'N/A')} — {student} scored {marks}."


async def query_syllabus(question: str, class_name: str) -> str:
    """Answer syllabus questions for a given class using the RAG pipeline (stub).

    Returns a placeholder until Phase 8 wires up the document store.
    """
    # TODO: Phase 8 — replace with RAG pipeline querying the document store
    return "Syllabus RAG not yet connected — add documents in Phase 8"


# ── Existing read tools (kept from initial scaffold) ─────────────────────────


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


# Register all tools here — mirrored into app/agents/router.py via TOOL_REGISTRY
TOOLS = [
    mark_attendance,
    get_student_list,
    submit_marks,
    query_syllabus,
    get_student_attendance,
    get_course_schedule,
]
