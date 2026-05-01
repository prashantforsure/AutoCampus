import logging
from typing import Any

from app.services.erpnext import ERPNextClient

logger = logging.getLogger(__name__)


async def get_enrollment_summary() -> dict[str, Any]:
    """Fetch overall student enrollment counts across all programs."""
    client = ERPNextClient()
    # TODO: verify endpoint
    return await client.get(
        "/api/resource/Student Applicant",
        params={"limit": 500},
    )


async def get_fee_collection_summary(academic_term: str) -> dict[str, Any]:
    """Fetch fee collection summary for a given academic term."""
    client = ERPNextClient()
    # TODO: verify endpoint
    return await client.get(
        "/api/resource/Fee Structure",
        params={"filters": f'[["academic_term","{academic_term}"]]'},
    )


async def get_teacher_list() -> dict[str, Any]:
    """Fetch all instructors registered in the system."""
    client = ERPNextClient()
    # TODO: verify endpoint
    return await client.get(
        "/api/resource/Instructor",
        params={"limit": 300},
    )


# Register all tools here and mirror into app/agents/router.py TOOL_REGISTRY
TOOLS = [get_enrollment_summary, get_fee_collection_summary, get_teacher_list]
