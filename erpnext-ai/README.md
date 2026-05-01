# NextERP Agent

Agentic AI layer on top of ERPNext Education Module.
Serves 200 teachers and 4,000 students through a WhatsApp interface.

## Stack

| Layer | Technology |
|---|---|
| API | FastAPI (async), Python 3.12 |
| AI | Claude Sonnet via PydanticAI (tool-calling) |
| Messaging | WATI (WhatsApp Business API) |
| Queue | Redis + Celery |
| ERP | ERPNext v14/v15 REST API |

## Quick Start (Docker)

```bash
cp .env.example .env
# Fill in your credentials in .env
docker-compose up
```

App will be available at `http://localhost:8000`.
Health check: `GET /health`

## Local Development

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
cp .env.example .env        # fill in credentials
uvicorn app.main:app --reload
```

## Running Tests

```bash
pytest
```

## Project Structure

```
app/
├── api/          # FastAPI routes (WATI webhook)
├── agents/       # Agent router and conversation state
├── tools/        # Tool functions per user role (teacher/student/admin)
├── services/     # ERPNext client, WATI client, Redis session, voice
├── middleware/   # Auth and rate-limiting
└── workers/      # Celery task queue
tests/
├── fixtures/     # JSON payloads for mocking
└── test_*.py     # Pytest test files
```

## Coding Standards

See [CLAUDE.md](CLAUDE.md) for all conventions.
