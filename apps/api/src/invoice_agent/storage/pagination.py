import base64
import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Cursor:
    created_at: datetime
    document_id: uuid.UUID

    def encode(self) -> str:
        raw = f"{self.created_at.isoformat()}|{self.document_id}"
        return base64.urlsafe_b64encode(raw.encode()).decode()

    @classmethod
    def decode(cls, token: str) -> Cursor:
        try:
            created_at, document_id = base64.urlsafe_b64decode(token.encode()).decode().split("|")
            return cls(datetime.fromisoformat(created_at), uuid.UUID(document_id))
        except ValueError as error:
            raise ValueError("invalid cursor") from error


@dataclass(frozen=True)
class Page[T]:
    items: tuple[T, ...]
    next_cursor: str | None
