import httpx
import pytest
import respx

from app.services.erpnext import ERPNextClient, ERPNextError

BASE = "https://erp.test.example.com"
USER_URL = f"{BASE}/api/resource/User"

# Shared teacher and student payloads
_TEACHER_PAYLOAD = {
    "data": [
        {
            "name": "jane@school.edu",
            "full_name": "Jane Smith",
            "roles": [{"role": "Teacher"}],
        }
    ]
}
_STUDENT_PAYLOAD = {
    "data": [
        {
            "name": "stu001@school.edu",
            "full_name": "Arjun Patel",
            "roles": [{"role": "Student"}],
        }
    ]
}
_EMPTY_PAYLOAD = {"data": []}


@pytest.fixture
def client() -> ERPNextClient:
    return ERPNextClient(base_url=BASE, api_key="test-key", api_secret="test-secret")


# ------------------------------------------------------------------
# get_user_by_phone
# ------------------------------------------------------------------


@respx.mock
async def test_get_user_by_phone_teacher(client: ERPNextClient) -> None:
    respx.get(USER_URL).mock(return_value=httpx.Response(200, json=_TEACHER_PAYLOAD))

    user = await client.get_user_by_phone("919876543210")

    assert user is not None
    assert user["name"] == "jane@school.edu"
    assert user["full_name"] == "Jane Smith"
    # Child-table rows must be normalised to plain strings
    assert user["roles"] == ["Teacher"]


@respx.mock
async def test_get_user_by_phone_student(client: ERPNextClient) -> None:
    respx.get(USER_URL).mock(return_value=httpx.Response(200, json=_STUDENT_PAYLOAD))

    user = await client.get_user_by_phone("919123456789")

    assert user is not None
    assert user["roles"] == ["Student"]


@respx.mock
async def test_get_user_by_phone_not_found(client: ERPNextClient) -> None:
    respx.get(USER_URL).mock(return_value=httpx.Response(200, json=_EMPTY_PAYLOAD))

    user = await client.get_user_by_phone("919000000000")

    assert user is None


@respx.mock
async def test_get_user_by_phone_erpnext_500(client: ERPNextClient) -> None:
    respx.get(USER_URL).mock(
        return_value=httpx.Response(500, json={"message": "Internal Server Error"})
    )

    with pytest.raises(ERPNextError) as exc_info:
        await client.get_user_by_phone("919876543210")

    assert exc_info.value.status_code == 500


# ------------------------------------------------------------------
# get_role
# ------------------------------------------------------------------


@respx.mock
async def test_get_role_teacher(client: ERPNextClient) -> None:
    respx.get(USER_URL).mock(return_value=httpx.Response(200, json=_TEACHER_PAYLOAD))

    role = await client.get_role("919876543210")

    assert role == "Teacher"


@respx.mock
async def test_get_role_student(client: ERPNextClient) -> None:
    respx.get(USER_URL).mock(return_value=httpx.Response(200, json=_STUDENT_PAYLOAD))

    role = await client.get_role("919123456789")

    assert role == "Student"


@respx.mock
async def test_get_role_unknown_when_not_found(client: ERPNextClient) -> None:
    respx.get(USER_URL).mock(return_value=httpx.Response(200, json=_EMPTY_PAYLOAD))

    role = await client.get_role("919000000000")

    assert role == "Unknown"


@respx.mock
async def test_get_role_unknown_when_no_matching_role(client: ERPNextClient) -> None:
    payload = {
        "data": [
            {
                "name": "guest@school.edu",
                "full_name": "Guest User",
                "roles": [{"role": "Guest"}],
            }
        ]
    }
    respx.get(USER_URL).mock(return_value=httpx.Response(200, json=payload))

    role = await client.get_role("919111111111")

    assert role == "Unknown"


@respx.mock
async def test_get_role_instructor_maps_to_teacher(client: ERPNextClient) -> None:
    payload = {
        "data": [
            {
                "name": "prof@school.edu",
                "full_name": "Prof Kumar",
                "roles": [{"role": "Instructor"}],
            }
        ]
    }
    respx.get(USER_URL).mock(return_value=httpx.Response(200, json=payload))

    role = await client.get_role("919222222222")

    assert role == "Teacher"
