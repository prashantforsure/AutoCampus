import json

import httpx
import pytest
import respx

from app.tools.teacher import get_course_schedule, get_student_attendance, submit_marks

ERPNEXT_BASE = "https://erp.test.example.com"


@pytest.fixture
def mock_responses() -> dict:
    with open("tests/fixtures/erpnext_mock_responses.json") as f:
        return json.load(f)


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
async def test_submit_marks(mock_responses: dict) -> None:
    expected = mock_responses["submit_marks_response"]
    respx.post(f"{ERPNEXT_BASE}/api/resource/Assessment Result").mock(
        return_value=httpx.Response(200, json=expected)
    )
    result = await submit_marks("EDU-STU-00002", "MATH-101", "QUIZ-1", 92.0)
    assert result["data"]["total_score"] == 92.0


@respx.mock
async def test_get_student_attendance_timeout() -> None:
    respx.get(f"{ERPNEXT_BASE}/api/resource/Student Attendance").mock(
        side_effect=httpx.TimeoutException("timed out")
    )
    with pytest.raises(httpx.TimeoutException):
        await get_student_attendance("MATH-101", "2024-05-01")
