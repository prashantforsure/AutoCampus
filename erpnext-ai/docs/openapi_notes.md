# ERPNext REST API Notes

Reference for ERPNext v14/v15 Education Module endpoints used by this agent.
All endpoints are relative to `{ERPNEXT_BASE_URL}`.

## Authentication

Token-based auth on every request:

```
Authorization: token {ERPNEXT_API_KEY}:{ERPNEXT_API_SECRET}
```

## Education Module Endpoints

| Endpoint | Method | Verified | Notes |
|---|---|---|---|
| `/api/resource/Student Attendance` | GET | TODO | Filter by `student`, `course`, `date` |
| `/api/resource/Assessment Result` | GET | TODO | Student marks per assessment plan |
| `/api/resource/Assessment Result` | POST | TODO | Submit new mark entry |
| `/api/resource/Fees` | GET | TODO | Fee payment status per student |
| `/api/resource/Course Schedule` | GET | TODO | Teacher timetable; filter by `instructor` |
| `/api/resource/Student Group` | GET | TODO | Student timetable via group membership |
| `/api/resource/Student Applicant` | GET | TODO | Enrollment summary |
| `/api/resource/Fee Structure` | GET | TODO | Fee collection per academic term |
| `/api/resource/Instructor` | GET | TODO | All registered instructors |

## Common Query Parameters

| Parameter | Type | Example |
|---|---|---|
| `filters` | JSON array | `[["student","=","EDU-STU-00001"]]` |
| `fields` | Comma-separated string | `"name,student,status"` |
| `limit` | Integer | `100` (default 20, max 500) |
| `order_by` | String | `"date desc"` |

## ERPNext Filter Syntax

```python
# Single filter
params={"filters": '[["student","=","EDU-STU-00001"]]'}

# Multiple filters (AND)
params={"filters": '[["course","=","MATH-101"],["date","=","2024-05-01"]]'}

# Date range
params={"filters": '[["date",">=","2024-05-01"],["date","<=","2024-05-31"]]'}
```

## WATI Webhook (Inbound)

WATI POSTs to `/webhook/wati` for every incoming WhatsApp event.

```json
{
  "type": "message",
  "isIncoming": true,
  "waId": "919876543210",
  "text": { "body": "user message here" },
  "timestamp": "1714636800"
}
```

Validated via `x-wati-token` header (constant-time comparison).

## Audio / Voice Pipeline

WhatsApp voice notes arrive on the webhook as `audio` message type with a `media_url`.

### Download

`VoiceTranscriptionService._download()` fetches the file from the WATI CDN URL:

```
GET {media_url}
Authorization: Bearer {WATI_API_TOKEN}
```

Timeout: 30 s. Supported MIME types: `audio/ogg`, `audio/mpeg`, `audio/mp4`,
`audio/wav`, `audio/webm`, `audio/x-m4a`, `audio/aac`.
Any other `content-type` raises `ValueError` and the message falls back to a
`[voice message - transcription pending]` placeholder in the webhook handler.

### Transcription backend

**Anthropic Messages API** does not currently support audio input; the primary
transcription backend is **OpenAI Whisper** (`whisper-1`).

```
POST https://api.openai.com/v1/audio/transcriptions
Authorization: Bearer {OPENAI_API_KEY}
Content-Type: multipart/form-data

model=whisper-1
file=<audio bytes>
```

The `OPENAI_API_KEY` environment variable must be set; if it is absent the
service raises `RuntimeError` at transcription time and the webhook returns the
placeholder text rather than crashing.

### Error handling summary

| Failure | Behaviour |
|---|---|
| Download timeout | `httpx.TimeoutException` propagates; webhook logs and uses placeholder |
| HTTP 4xx/5xx on download | `httpx.HTTPStatusError` propagates; webhook uses placeholder |
| Unsupported MIME type | `ValueError`; webhook uses placeholder |
| Whisper quota / API error | `openai.OpenAIError` propagates; webhook uses placeholder |
| Empty transcription returned | `ValueError`; webhook uses placeholder |

## Known Issues / TODOs

- All ERPNext endpoint paths above are based on the ERPNext Education Module schema.
  Verify each against a live v14/v15 instance before using in production.
- The `Student Attendance` doctype field names may differ between v14 and v15.
- `Assessment Result` POST may require `docstatus: 1` to submit formally.
