from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from invoice_agent.chat.limits import ChatLimits
from invoice_agent.invoices.limits import UploadLimits
from invoice_agent.storage.db import asyncpg_url

LOCAL_DATABASE_URL = "postgresql+asyncpg://invoice:invoice@localhost:5433/invoice_agent"


class DatabaseSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = LOCAL_DATABASE_URL

    @field_validator("database_url")
    @classmethod
    def use_asyncpg(cls, value: str) -> str:
        return asyncpg_url(value)


class Settings(DatabaseSettings):
    gemini_api_key: SecretStr
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_timeout_seconds: int = 90
    max_upload_mb: int = 10
    worker_concurrency: int = 2
    worker_idle_seconds: float = 3600
    housekeeping_interval_seconds: float = 3600
    cookie_secure: bool = True
    allowed_origins: list[str] = ["http://localhost:3000", "http://localhost:8000"]
    guest_upload_limit: int = 3
    member_daily_upload_limit: int = 20
    daily_upload_cap: int = 300
    chat_guest_daily_limit: int = 20
    chat_member_daily_limit: int = 50
    chat_daily_cap: int = 500
    mailbox_address: str | None = None
    imap_host: str = "imap.gmail.com"
    imap_password: SecretStr | None = None
    mail_poll_seconds: float = 300

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def mail_enabled(self) -> bool:
        return bool(self.mailbox_address and self.imap_password)

    @property
    def upload_limits(self) -> UploadLimits:
        return UploadLimits(
            guest_total=self.guest_upload_limit,
            member_daily=self.member_daily_upload_limit,
            daily_cap=self.daily_upload_cap,
        )

    @property
    def chat_limits(self) -> ChatLimits:
        return ChatLimits(
            guest_daily=self.chat_guest_daily_limit,
            member_daily=self.chat_member_daily_limit,
            daily_cap=self.chat_daily_cap,
        )
