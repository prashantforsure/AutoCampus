import logging
from typing import Any

from app.services.erpnext import ERPNextClient

logger = logging.getLogger(__name__)


# ── Phase 7 tools ─────────────────────────────────────────────────────────────


async def get_fee_balance(student: str) -> dict[str, Any]:
    """Return the authenticated student's current fee balance.

    SECURITY: student must always be the authenticated user's own ERPNext ID.
    Never accept a student ID supplied by the end-user in chat.

    Returns a dict with keys: total_due, paid, balance, due_date.
    """
    client = ERPNextClient()
    # TODO: verify endpoint — spec references Fee Schedule; using Fees (per-student records)
    data = await client.get(
        "/api/resource/Fees",
        params={
            "filters": f'[["student","=","{student}"]]',
            "fields": '["total_amount","paid_amount","outstanding_amount","due_date"]',
        },
    )
    records: list[dict[str, Any]] = data.get("data", [])
    if not records:
        return {"total_due": 0.0, "paid": 0.0, "balance": 0.0, "due_date": None}

    total_due = sum(float(r.get("total_amount") or 0) for r in records)
    paid = sum(float(r.get("paid_amount") or 0) for r in records)
    balance = sum(float(r.get("outstanding_amount") or 0) for r in records)
    due_date: str | None = records[0].get("due_date")
    return {"total_due": total_due, "paid": paid, "balance": balance, "due_date": due_date}


async def get_payment_link(student: str) -> str:
    """Return a payment URL for the student's pending fee, if one exists.

    SECURITY: student must always be the authenticated user's own ERPNext ID.

    Returns the payment URL string or a message directing the student to the
    accounts office if no active payment request is found.
    """
    client = ERPNextClient()
    # TODO: verify endpoint — ERPNext payment link generation depends on gateway config
    data = await client.get(
        "/api/resource/Payment Request",
        params={
            "filters": f'[["party","=","{student}"],["docstatus","=","1"]]',
            "fields": '["name","payment_url"]',
        },
    )
    records: list[dict[str, Any]] = data.get("data", [])
    if not records or not records[0].get("payment_url"):
        return "No pending payment link found. Please contact the accounts office."
    return str(records[0]["payment_url"])


async def submit_leave_application(
    student: str,
    from_date: str,
    to_date: str,
    reason: str,
) -> str:
    """Submit a leave application for the authenticated student.

    SECURITY: student must always be the authenticated user's own ERPNext ID.

    from_date / to_date must be ISO 8601 strings (YYYY-MM-DD).
    Returns a confirmation string with the new document name.
    """
    client = ERPNextClient()
    # TODO: verify endpoint — Student Leave Application is a standard Education doctype
    result = await client.post(
        "/api/resource/Student Leave Application",
        json={
            "student": student,
            "from_date": from_date,
            "to_date": to_date,
            "reason": reason,
        },
    )
    doc = result.get("data", {})
    return (
        f"Leave application submitted: {doc.get('name', 'N/A')} "
        f"({from_date} to {to_date})."
    )


async def request_transcript(student: str) -> str:
    """Create a transcript request record for the authenticated student.

    SECURITY: student must always be the authenticated user's own ERPNext ID.

    Returns a confirmation string. Expected processing time is 3-5 working days.
    """
    client = ERPNextClient()
    # TODO: verify endpoint — Student Document Request may be a custom doctype
    result = await client.post(
        "/api/resource/Student Document Request",
        json={
            "student": student,
            "document_type": "Transcript",
            "status": "Requested",
        },
    )
    doc = result.get("data", {})
    return (
        f"Transcript request submitted: {doc.get('name', 'N/A')}. "
        "Expected processing time: 3-5 working days."
    )


async def get_exam_schedule(student: str, academic_year: str) -> list[dict[str, Any]]:
    """Fetch upcoming exam dates, venues, and subjects for the student.

    SECURITY: student must always be the authenticated user's own ERPNext ID.

    Returns a list of dicts with keys: subject, exam_date, from_time, to_time, room.
    """
    client = ERPNextClient()
    # TODO: verify endpoint — Examination Schedule may require student_group lookup
    data = await client.get(
        "/api/resource/Examination Schedule",
        params={
            "filters": (
                f'[["student","=","{student}"],'
                f'["academic_year","=","{academic_year}"]]'
            ),
            "fields": '["subject","exam_date","from_time","to_time","room","academic_year"]',
        },
    )
    return data.get("data", [])


async def get_performance_summary(student: str, academic_year: str) -> dict[str, Any]:
    """Fetch assessment results and compute a performance summary.

    SECURITY: student must always be the authenticated user's own ERPNext ID.

    Computes percentage scores per assessment, calculates the average, and
    identifies weak subjects (below 50%). Returns:
    {average, weak_subjects, total_assessments}
    """
    client = ERPNextClient()
    # TODO: verify endpoint — academic_year field on Assessment Result varies by ERPNext version
    data = await client.get(
        "/api/resource/Assessment Result",
        params={
            "filters": (
                f'[["student","=","{student}"],'
                f'["academic_year","=","{academic_year}"]]'
            ),
            "fields": '["course","total_score","maximum_score","assessment_plan"]',
        },
    )
    results: list[dict[str, Any]] = data.get("data", [])
    if not results:
        return {"average": 0.0, "weak_subjects": [], "total_assessments": 0}

    percentages: list[float] = []
    weak: list[str] = []
    for r in results:
        max_score = float(r.get("maximum_score") or 100.0)
        score = float(r.get("total_score") or 0.0)
        pct = (score / max_score) * 100.0
        percentages.append(pct)
        if pct < 50.0:
            weak.append(str(r.get("course", "Unknown")))

    avg = sum(percentages) / len(percentages)
    return {
        "average": round(avg, 2),
        "weak_subjects": sorted(set(weak)),
        "total_assessments": len(results),
    }


# ── Existing read tools (kept from initial scaffold) ─────────────────────────


async def get_my_attendance(student_id: str) -> dict[str, Any]:
    """Fetch the authenticated student's own attendance records across all courses."""
    client = ERPNextClient()
    # TODO: verify endpoint
    return await client.get(
        "/api/resource/Student Attendance",
        params={"filters": f'[["student","{student_id}"]]'},
    )


async def get_my_marks(student_id: str) -> dict[str, Any]:
    """Fetch the authenticated student's raw assessment results."""
    client = ERPNextClient()
    # TODO: verify endpoint
    return await client.get(
        "/api/resource/Assessment Result",
        params={"filters": f'[["student","{student_id}"]]'},
    )


async def get_timetable(student_id: str) -> dict[str, Any]:
    """Fetch the timetable for the authenticated student's enrolled student groups."""
    client = ERPNextClient()
    # TODO: verify endpoint
    return await client.get(
        "/api/resource/Student Group",
        params={"filters": f'[["student","{student_id}"]]'},
    )


# Register all tools here — mirrored into app/agents/router.py via TOOL_REGISTRY
TOOLS = [
    get_fee_balance,
    get_payment_link,
    submit_leave_application,
    request_transcript,
    get_exam_schedule,
    get_performance_summary,
    get_my_attendance,
    get_my_marks,
    get_timetable,
]
