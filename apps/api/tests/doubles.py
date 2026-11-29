from argon2 import PasswordHasher
from pydantic_settings import SettingsConfigDict

from invoice_agent.accounts.passwords import Passwords
from invoice_agent.config import Settings


class MemoryFileStore:
    def __init__(self) -> None:
        self.files: dict[str, bytes] = {}

    async def save(self, key: str, content: bytes) -> None:
        self.files[key] = content

    async def load(self, key: str) -> bytes:
        try:
            return self.files[key]
        except KeyError as error:
            raise FileNotFoundError(key) from error


def fast_passwords() -> Passwords:
    return Passwords(PasswordHasher(time_cost=1, memory_cost=8, parallelism=1))


class IsolatedSettings(Settings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")
