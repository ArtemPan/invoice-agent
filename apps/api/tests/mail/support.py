from collections.abc import Sequence
from datetime import UTC, datetime
from email.message import EmailMessage
from email.utils import format_datetime

from invoice_agent.mail.mailbox import RawMail

MAILBOX = "invoice.agent.artem@gmail.com"


def mail(
    to: str,
    *,
    attachments: Sequence[tuple[str, bytes, str]] = (("inv-1042.pdf", b"%PDF-1.7 by email", "application/pdf"),),
    subject: str = "Invoice INV-1042",
    sender: str = "Accounts <accounts@northwind.example>",
    sent_at: datetime | None = None,
) -> bytes:
    message = EmailMessage()
    message["From"] = sender
    message["To"] = to
    message["Subject"] = subject
    message["Date"] = format_datetime(sent_at or datetime.now(UTC))
    message.set_content("Please find the invoice attached.")
    for filename, content, content_type in attachments:
        maintype, subtype = content_type.split("/")
        message.add_attachment(content, maintype=maintype, subtype=subtype, filename=filename)
    return message.as_bytes()


class FakeMailbox:
    def __init__(self, *mails: bytes, received_at: datetime | None = None) -> None:
        arrived = received_at or datetime.now(UTC)
        self.waiting = [
            RawMail(str(number), content, received_at=arrived) for number, content in enumerate(mails, start=1)
        ]
        self.discarded: list[str] = []
        self.closed = False

    async def collect(self, limit: int) -> list[RawMail]:
        return self.waiting[:limit]

    async def close(self) -> None:
        self.closed = True

    async def discard(self, mails: Sequence[RawMail]) -> None:
        self.discarded.extend(mail.uid for mail in mails)
        self.waiting = [mail for mail in self.waiting if mail not in mails]
