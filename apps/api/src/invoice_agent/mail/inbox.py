import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class InboxEntry:
    id: uuid.UUID
    received_at: datetime
    sender: str
    subject: str
    queued: int
    outcome: str
