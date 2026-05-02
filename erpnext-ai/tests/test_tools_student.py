import json

import httpx
import pytest
import respx

from app.services.erpnext import ERPNextError
from app.tools.student import (
    get_exam_schedule,
    get_fee_balance,
    get_my_attendance,
    get_my_marks,
    get_payment_link,
    get_performance_summary,
    get_timetable,
    request_transcript,
    submit_leave_application,
)

ERPNEXT_BASE = "https://erp.test.example.com"
STUDENT_ID = "EDU-STU-00001"


@pytest.fixture
def mock_responses() -> dict:
    with open("tests/fixtures/erpnext_mock_responses.json") as f:
        return json.load(f)


# ── get_fee_balance ───────────────────────────────────────────────────────────


@respx.mock
async def test_get_fee_balance(mock_responses: dict) -> None:
    respx.get(f"{ERPNEXT_BASE}/api/resource/Fees").mock(
        return_value=httpx.Response(200, json=mock_responses["fee_records"])
    )
    result = await get_fee_balance(STUDENT_ID)
    assert result["total_due"] == 15000.0
    assert result["paid"] == 10000.0
    assert result["balance"] == 5000.0
    assert result["due_date"] == "2024-06-30"


@respx.mock
async def test_get_fee_balance_no_records() -> None:
    """No fee records → zero values returned, no error raised."""
    respx.get(f"{ERPNEXT_BASE}/api/resource/Fees").mock(
        return_value=httpx.Response(200, json={"data": []})
    )
    result = await get_fee_balance(STUDENT_ID)
    assert result == {"total_due": 0.0, "paid": 0.0, "balance": 0.0, "due_date": None}


@respx.mock
async def test_get_fee_balance_http_error() -> None:
    """ERPNext error propagates as ERPNextError."""
    respx.get(f"{ERPNEXT_BASE}/api/resource/Fees").mock(
        return_value=httpx.Response(500, json={"exc": "Server Error"})
    )
    with pytest.raises(ERPNextError):
        await get_fee_balance(STUDENT_ID)


# ── get_payment_link ──────────────────────────────────────────────────────────


@respx.mock
async def test_get_payment_link(mock_responses: dict) -> None:
    respx.get(f"{ERPNEXT_BASE}/api/resource/Payment Request").mock(
        return_value=httpx.Response(200, json=mock_responses["payment_request_list"])
    )
    result = await get_payment_link(STUDENT_ID)
    assert result == "https://pay.example.com/pr/PR-00001"


@respx.mock
async def test_get_payment_link_not_found() -> None:
    """No active payment request → friendly fallback message."""
    respx.get(f"{ERPNEXT_BASE}/api/resource/Payment Request").mock(
        return_value=httpx.Response(200, json={"data": []})
    )
    result = await get_payment_link(STUDENT_ID)
    assert "accounts office" in result


@respx.mock
async def test_get_payment_link_missing_url() -> None:
    """Record exists but payment_url is empty → friendly fallback."""
    respx.get(f"{ERPNEXT_BASE}/api/resource/Payment Request").mock(
        return_value=httpx.Response(
            200, json={"data": [{"name": "PR-00002", "payment_url": ""}]}
        )
    )
    result = await get_payment_link(STUDENT_ID)
    assert "accounts office" in result


# ── submit_leave_application ──────────────────────────────────────────────────


@respx.mock
async def test_submit_leave_application(mock_responses: dict) -> None:
    respx.post(f"{ERPNEXT_BASE}/api/resource/Student Leave Application").mock(
        return_value=httpx.Response(200, json=mock_responses["leave_application_response"])
    )
    result = await submit_leave_application(
        student=STUDENT_ID,
        from_date="2024-05-15",
        to_date="2024-05-16",
        reason="Medical",
    )
    assert "SLA-00001" in result
    assert "2024-05-15" in result
    assert "2024-05-16" in result


@respx.mock
async def test_submit_leave_application_http_error() -> None:
    """ERPNext validation error (422) propagates as ERPNextError."""
    respx.post(f"{ERPNEXT_BASE}/api/resource/Student Leave Application").mock(
        return_value=httpx.Response(422, json={"exc": "ValidationError"})
    )
    with pytest.raises(ERPNextError):
        await submit_leave_application(
            student=STUDENT_ID,
            from_date="2024-05-15",
            to_date="2024-05-14",  # invalid: to before from
            reason="Test",
        )


# ── request_transcript ────────────────────────────────────────────────────────


@respx.mock
async def test_request_transcript(mock_responses: dict) -> None:
    respx.post(f"{ERPNEXT_BASE}/api/resource/Student Document Request").mock(
        return_value=httpx.Response(200, json=mock_responses["transcript_request_response"])
    )
    result = await request_transcript(STUDENT_ID)
    assert "SDR-00001" in result
    assert "3-5 working days" in result


@respx.mock
async def test_request_transcript_http_error() -> None:
    respx.post(f"{ERPNEXT_BASE}/api/resource/Student Document Request").mock(
        return_value=httpx.Response(500, json={"exc": "Server Error"})
    )
    with pytest.raises(ERPNextError):
        await request_transcript(STUDENT_ID)


# ── get_exam_schedule ─────────────────────────────────────────────────────────


@respx.mock
async def test_get_exam_schedule(mock_responses: dict) -> None:
    respx.get(f"{ERPNEXT_BASE}/api/resource/Examination Schedule").mock(
        return_value=httpx.Response(200, json=mock_responses["exam_schedule_list"])
    )
    result = await get_exam_schedule(STUDENT_ID, "2023-24")
    assert len(result) == 2
    assert result[0]["subject"] == "Mathematics"
    assert result[1]["room"] == "Hall B"


@respx.mock
async def test_get_exam_schedule_empty() -> None:
    """No exams found → empty list, no error."""
    respx.get(f"{ERPNEXT_BASE}/api/resource/Examination Schedule").mock(
        return_value=httpx.Response(200, json={"data": []})
    )
    result = await get_exam_schedule(STUDENT_ID, "2023-24")
    assert result == []


# ── get_performance_summary ───────────────────────────────────────────────────


@respx.mock
async def test_get_performance_summary(mock_responses: dict) -> None:
    """Average and weak-subject detection computed correctly."""
    respx.get(f"{ERPNEXT_BASE}/api/resource/Assessment Result").mock(
        return_value=httpx.Response(200, json=mock_responses["assessment_results_list"])
    )
    result = await get_performance_summary(STUDENT_ID, "2023-24")
    # (78.5 + 45.0 + 82.0) / 3 = 68.5
    assert result["average"] == 68.5
    assert result["total_assessments"] == 3
    # Physics (45%) is below 50% threshold
    assert "Physics" in result["weak_subjects"]
    assert "Mathematics" not in result["weak_subjects"]
    assert "Chemistry" not in result["weak_subjects"]


@respx.mock
async def test_get_performance_summary_no_results() -> None:
    """No assessment results → zero values, no error."""
    respx.get(f"{ERPNEXT_BASE}/api/resource/Assessment Result").mock(
        return_value=httpx.Response(200, json={"data": []})
    )
    result = await get_performance_summary(STUDENT_ID, "2023-24")
    assert result == {"average": 0.0, "weak_subjects": [], "total_assessments": 0}


# ── Existing read tools ───────────────────────────────────────────────────────


@respx.mock
async def test_get_my_attendance(mock_responses: dict) -> None:
    respx.get(f"{ERPNEXT_BASE}/api/resource/Student Attendance").mock(
        return_value=httpx.Response(200, json=mock_responses["attendance_list"])
    )
    result = await get_my_attendance(STUDENT_ID)
    assert "data" in result
    assert result["data"][0]["student"] == "EDU-STU-00001"


@respx.mock
async def test_get_my_marks(mock_responses: dict) -> None:
    respx.get(f"{ERPNEXT_BASE}/api/resource/Assessment Result").mock(
        return_value=httpx.Response(200, json=mock_responses["assessment_result"])
    )
    result = await get_my_marks(STUDENT_ID)
    assert "data" in result


@respx.mock
async def test_get_timetable_http_error() -> None:
    respx.get(f"{ERPNEXT_BASE}/api/resource/Student Group").mock(
        return_value=httpx.Response(403, json={"message": "Forbidden"})
    )
    with pytest.raises(ERPNextError):
        await get_timetable(STUDENT_ID)
