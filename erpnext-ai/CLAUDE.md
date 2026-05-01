# CLAUDE.md — NextERP Agent

Coding standards and conventions for the NextERP Agent project.
This file is the authoritative reference — follow it in every session.

## Code Style

- **Formatter**: Black (line length 88). Run `black .` before committing.
- **Import sorting**: isort with `profile = "black"`. Run `isort .` before committing.
- **Type hints**: Mandatory on all function signatures — parameters and return types, no exceptions.
- **Python version**: 3.12+. Use modern syntax: `X | Y` unions, `list[str]`, `dict[str, Any]`, etc.

## Naming Conventions

| Construct | Convention | Example |
|---|---|---|
| Functions / methods / variables | `snake_case` | `get_student_attendance` |
| Classes | `PascalCase` | `ERPNextClient` |
| Module-level constants | `UPPER_SNAKE_CASE` | `SESSION_TTL` |
| Private helpers | `_leading_underscore` | `_build_auth_header` |

## Async Rules

- All ERPNext and WATI API calls must be `async` using `httpx.AsyncClient`.
- **Never use `time.sleep()`** — always `await asyncio.sleep()`.
- Every async ERPNext call must have a **10-second timeout**: `httpx.Timeout(10.0)`.

## Error Handling

All ERPNext service calls must follow this pattern:

```python
try:
    result = await client.get(path, params=params)
except httpx.TimeoutException:
    logger.error("erpnext_timeout", extra={"path": path})
    raise
except httpx.HTTPStatusError as exc:
    logger.error(
        "erpnext_http_error",
        extra={"path": path, "status": exc.response.status_code},
    )
    raise
```

Use structured log messages (key=value in `extra={}` dict). Never use f-strings with sensitive data.

## Security Rules

- **Never log phone numbers, student names, national IDs, or any PII in plaintext.**
  Log only ERPNext system IDs (e.g., `"EDU-STU-00001"`) when a user reference is needed.
- Webhook tokens must be validated via constant-time comparison: `hmac.compare_digest`.
- All secrets come from environment variables via `app.config.settings`. Never hardcode credentials.
- No PII in Redis keys — use ERPNext user IDs or hashed references only.

## Tool Registration

When adding a new tool function in `app/tools/`:

1. Add it to the `TOOLS` list at the bottom of that module.
2. **Immediately** register it in `app/agents/router.py` in `TOOL_REGISTRY`.

## Testing Rules

- Every tool function must have at least one unit test in `tests/test_tools_<module>.py`.
- Mock all ERPNext HTTP calls with `respx`. Use fixtures from `tests/fixtures/erpnext_mock_responses.json`.
- Use `pytest-asyncio` with `asyncio_mode = "auto"` — no need for `@pytest.mark.asyncio`.
- Test files follow the pattern `test_<module>.py`.

## Uncertain ERPNext Endpoints

Mark any endpoint not yet verified against a live ERPNext instance:

```python
# TODO: verify endpoint
await client.get("/api/resource/SomeDocType", params={"filter": value})
```

## File Creation Rule

After creating any new file, show its path and a 2-line summary in the conversation.
