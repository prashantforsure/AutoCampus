import json
from unittest.mock import AsyncMock, patch

import httpx
import pytest
import respx

from app.services.erpnext import ERPNextError
from app.tools.teacher import (
    get_course_schedule,
    get_student_attendance,
    get_student_list,
    mark_attendance,
    query_syllabus,
    submit_marks,
)

ERPNEXT_BASE = "https://erp.test.example.com"


@pytest.fixture
def mock_responses() -> dict:
    with open("tests/fixtures/erpnext_mock_responses.json") as f:
        return json.load(f)


# ── Existing read tools ──────────────────────────────────────────────────────


@respx.mock
async def test_get_student_attendance(mock_responses: dict) -> None:
    expected = mock_responses["attendance_list"]
    respx.get(f"{ERPNEXT_BASE}/api/resource/Student Attendance").mock(
        return_value=httpx.Response(200, json=expected)
    )
    result = await get_student_attendance("MATH-101", "2024-05-01")
    assert "data" in result
    assert len(result["data"]) == 2


@respx.mock
async def test_get_course_schedule(mock_responses: dict) -> None:
    expected = mock_responses["course_schedule"]
    respx.get(f"{ERPNEXT_BASE}/api/resource/Course Schedule").mock(
        return_value=httpx.Response(200, json=expected)
    )
    result = await get_course_schedule("EMP-00001")
    assert "data" in result
    assert result["data"][0]["course"] == "MATH-101"


@respx.mock
async def test_get_student_attendance_timeout() -> None:
    respx.get(f"{ERPNEXT_BASE}/api/resource/Student Attendance").mock(
        side_effect=httpx.TimeoutException("timed out")
    )
    with pytest.raises(httpx.TimeoutException):
        await get_student_attendance("MATH-101", "2024-05-01")


# ── get_student_list ─────────────────────────────────────────────────────────


@respx.mock
async def test_get_student_list(mock_responses: dict) -> None:
    respx.get(f"{ERPNEXT_BASE}/api/resource/Student Group").mock(
        return_value=httpx.Response(200, json=mock_responses["student_group_members"])
    )
    result = await get_student_list("MATH-101")
    assert len(result) == 2
    assert result[0]["student"] == "EDU-STU-00001"
    assert result[1]["student_name"] == "Bob Smith"


@respx.mock
async def test_get_student_list_empty_group() -> None:
    """Group exists but has no students → empty list."""
    respx.get(f"{ERPNEXT_BASE}/api/resource/Student Group").mock(
        return_value=httpx.Response(200, json={"data": [{"name": "EMPTY-101", "students": []}]})
    )
    result = await get_student_list("EMPTY-101")
    assert result == []


# ── mark_attendance ──────────────────────────────────────────────────────────


@respx.mock
async def test_mark_attendance_all_explicit(mock_responses: dict) -> None:
    """Explicit attendance dict — all students succeed."""
    respx.post(f"{ERPNEXT_BASE}/api/resource/Student Attendance").mock(
        return_value=httpx.Response(200, json=mock_responses["mark_attendance_response"])
    )
    result = await mark_attendance(
        student_group="MATH-101",
        date="2024-05-01",
        attendance={"EDU-STU-00001": "Present", "EDU-STU-00002": "Absent"},
    )
    assert "2 student(s) marked successfully" in result
    assert "failed" not in result


@respx.mock
async def test_mark_attendance_full_present_with_exceptions(mock_responses: dict) -> None:
    """full_present=True marks all Present except those in exceptions (→ Absent)."""
    respx.get(f"{ERPNEXT_BASE}/api/resource/Student Group").mock(
        return_value=httpx.Response(200, json=mock_responses["student_group_members"])
    )
    respx.post(f"{ERPNEXT_BASE}/api/resource/Student Attendance").mock(
        return_value=httpx.Response(200, json=mock_responses["mark_attendance_response"])
    )
    result = await mark_attendance(
        student_group="MATH-101",
        date="2024-05-01",
        full_present=True,
        exceptions=["EDU-STU-00002"],
    )
    assert "2 student(s) marked successfully" in result
    assert "failed" not in result


@respx.mock
async def test_mark_attendance_partial_failure() -> None:
    """Second POST returns 500 — result reports 1 success and 1 failure."""
    call_count = 0

    def _alternating(_request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return httpx.Response(200, json={"data": {"name": "ATT-OK"}})
        return httpx.Response(500, json={"exc": "Internal Server Error"})

    respx.post(f"{ERPNEXT_BASE}/api/resource/Student Attendance").mock(
        side_effect=_alternating
    )
    result = await mark_attendance(
        student_group="MATH-101",
        date="2024-05-01",
        attendance={"EDU-STU-00001": "Present", "EDU-STU-00002": "Present"},
    )
    assert "1 student(s) marked successfully" in result
    assert "1 failed" in result


async def test_mark_attendance_invalid_status() -> None:
    """Invalid status value is rejected without any HTTP call."""
    with patch("app.tools.teacher.ERPNextClient") as mock_cls:
        mock_client = AsyncMock()
        mock_cls.return_value = mock_client

        result = await mark_attendance(
            student_group="MATH-101",
            date="2024-05-01",
            attendance={"EDU-STU-00001": "Tardy"},
        )

    mock_client.post.assert_not_called()
    assert "0 student(s) marked successfully" in result
    assert "invalid status" in result


async def test_mark_attendance_empty_dict() -> None:
    """No attendance dict and full_present=False → early return."""
    result = await mark_attendance(student_group="MATH-101", date="2024-05-01")
    assert result == "No attendance records to submit."


# ── submit_marks ─────────────────────────────────────────────────────────────


@respx.mock
async def test_submit_marks(mock_responses: dict) -> None:
    respx.post(f"{ERPNEXT_BASE}/api/resource/Assessment Result").mock(
        return_value=httpx.Response(200, json=mock_responses["submit_marks_response"])
    )
    result = await submit_marks(
        assessment_plan="QUIZ-1",
        student="EDU-STU-00002",
        marks=92.0,
    )
    assert "EDU-STU-00002" in result
    assert "92.0" in result


@respx.mock
async def test_submit_marks_with_remarks(mock_responses: dict) -> None:
    respx.post(f"{ERPNEXT_BASE}/api/resource/Assessment Result").mock(
        return_value=httpx.Response(200, json=mock_responses["submit_marks_response"])
    )
    result = await submit_marks(
        assessment_plan="QUIZ-1",
        student="EDU-STU-00002",
        marks=92.0,
        remarks="Excellent work",
    )
    assert "EDU-STU-00002" in result


@respx.mock
async def test_submit_marks_erpnext_error() -> None:
    """ERPNext 422 (e.g. duplicate result) propagates as ERPNextError."""
    respx.post(f"{ERPNEXT_BASE}/api/resource/Assessment Result").mock(
        return_value=httpx.Response(422, json={"exc": "DuplicateEntryError"})
    )
    with pytest.raises(ERPNextError):
        await submit_marks(assessment_plan="QUIZ-1", student="EDU-STU-00002", marks=92.0)


# ── query_syllabus ────────────────────────────────────────────────────────────


async def test_query_syllabus_returns_stub() -> None:
    result = await query_syllabus("What topics are covered in Chapter 3?", "Grade 10")
    assert "Phase 8" in result
    assert "RAG" in result
