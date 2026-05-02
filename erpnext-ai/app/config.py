from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Anthropic
    anthropic_api_key: str

    # OpenAI (required for voice transcription via Whisper)
    openai_api_key: str = ""

    # ERPNext
    erpnext_base_url: str
    erpnext_api_key: str
    erpnext_api_secret: str
    erpnext_timeout: int = 10  # seconds

    # WATI
    wati_api_endpoint: str
    wati_api_token: str

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # Celery
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # Security
    secret_webhook_token: str

    # App
    environment: str = "development"


settings = Settings()
