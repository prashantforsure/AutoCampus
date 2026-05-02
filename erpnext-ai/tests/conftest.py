import os

# Set dummy env vars before any app module is imported.
# This prevents pydantic-settings from failing when .env is absent in CI/local tests.
os.environ.setdefault("ANTHROPIC_API_KEY", "test-anthropic-key")
os.environ.setdefault("ERPNEXT_BASE_URL", "https://erp.test.example.com")
os.environ.setdefault("ERPNEXT_API_KEY", "test-api-key")
os.environ.setdefault("ERPNEXT_API_SECRET", "test-api-secret")
os.environ.setdefault("WATI_API_ENDPOINT", "https://wati.test.example.com")
os.environ.setdefault("WATI_API_TOKEN", "test-wati-token")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("CELERY_BROKER_URL", "redis://localhost:6379/1")
os.environ.setdefault("CELERY_RESULT_BACKEND", "redis://localhost:6379/2")
os.environ.setdefault("SECRET_WEBHOOK_TOKEN", "test-webhook-token")
os.environ.setdefault("OPENAI_API_KEY", "test-openai-key")
