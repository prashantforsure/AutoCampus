import json

import httpx
import pytest
import respx

from app.services.erpnext import ERPNextError
from app.tools.student import get_fee_status, get_my_attendance, get_my_marks, get_timetable

ERPNEXT_BASE = "https://erp.test.example.com"


@pytest.fixture
def mock_responses() -> dict:
    with open("tests/fixtures/erpnext_mock_responses.json") as f:
        return json.load(f)


@respx.mock
async def test_get_my_attendance(mock_responses: dict) -> None:
    expected = mock_responses["attendance_list"]
    respx.get(f"{ERPNEXT_BASE}/api/resource/Student Attendance").mock(
        return_value=httpx.Response(200, json=expected)
    )
    result = await get_my_attendance("EDU-STU-00001")
    assert "data" in result
    assert result["data"][0]["student"] == "EDU-STU-00001"


@respx.mock
async def test_get_my_marks(mock_responses: dict) -> None:
    expected = mock_responses["assessment_result"]
    respx.get(f"{ERPNEXT_BASE}/api/resource/Assessment Result").mock(
        return_value=httpx.Response(200, json=expected)
    )
    result = await get_my_marks("EDU-STU-00001")
    assert "data" in result


@respx.mock
async def test_get_fee_status(mock_responses: dict) -> None:
    expected = mock_responses["fee_status"]
    respx.get(f"{ERPNEXT_BASE}/api/resource/Fees").mock(
        return_value=httpx.Response(200, json=expected)
    )
    result = await get_fee_status("EDU-STU-00001")
    assert "data" in result
    assert result["data"][0]["outstanding_amount"] == 5000.0


@respx.mock
async def test_get_timetable_http_error() -> None:
    respx.get(f"{ERPNEXT_BASE}/api/resource/Student Group").mock(
        return_value=httpx.Response(403, json={"message": "Forbidden"})
    )
    with pytest.raises(ERPNextError):
        await get_timetable("EDU-STU-00001")
