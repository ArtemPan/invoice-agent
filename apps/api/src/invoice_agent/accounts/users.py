import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

CLI_USER_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")
SHOWCASE_USER_ID = uuid.UUID("00000000-0000-4000-8000-000000000002")


class UserKind(StrEnum):
    GUEST = "guest"
    MEMBER = "member"
    SYSTEM = "system"


@dataclass(frozen=True)
class User:
    id: uuid.UUID
    kind: UserKind
    email: str | None
    created_at: datetime
    expires_at: datetime | None = None


def normalise_email(email: str) -> str:
    return email.strip().lower()
