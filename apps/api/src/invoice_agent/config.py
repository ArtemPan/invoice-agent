from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_DATABASE_URL = "postgresql+asyncpg://invoice:invoice@localhost:5433/invoice_agent"


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = LOCAL_DATABASE_URL


class Settings(DatabaseSettings):
    gemini_api_key: SecretStr
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_timeout_seconds: int = 90
    storage_dir: Path = Path("storage/documents")
    max_upload_mb: int = 10
    worker_concurrency: int = 2
    worker_idle_seconds: float = 1.0

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024
