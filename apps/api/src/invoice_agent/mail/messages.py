from dataclasses import dataclass
from datetime import datetime
from email import message_from_bytes, policy
from email.message import EmailMessage, Message
from email.utils import getaddresses, parsedate_to_datetime

RECIPIENT_HEADERS = ("To", "Cc", "Delivered-To", "X-Original-To")
PDF_TYPES = {"application/pdf", "application/x-pdf"}


@dataclass(frozen=True)
class Attachment:
    filename: str
    content: bytes


@dataclass(frozen=True)
class IncomingMail:
    sender: str
    subject: str
    recipients: tuple[str, ...]
    attachments: tuple[Attachment, ...]
    sent_at: datetime | None = None


def is_pdf(part: Message) -> bool:
    filename = (part.get_filename() or "").casefold()
    return part.get_content_type() in PDF_TYPES or filename.endswith(".pdf")


def pdf_attachments(message: EmailMessage) -> tuple[Attachment, ...]:
    found: list[Attachment] = []
    for part in message.walk():
        if part.is_multipart() or not is_pdf(part):
            continue
        content = part.get_payload(decode=True)
        if isinstance(content, bytes) and content:
            found.append(Attachment(part.get_filename() or "attachment.pdf", content))
    return tuple(found)


def sent_at(value: object) -> datetime | None:
    try:
        parsed = parsedate_to_datetime(str(value)) if value else None
    except TypeError, ValueError:
        return None
    return parsed if parsed is None or parsed.tzinfo else None


def parse_mail(raw: bytes) -> IncomingMail:
    message = message_from_bytes(raw, _class=EmailMessage, policy=policy.default)
    recipients = tuple(
        address.casefold()
        for header in RECIPIENT_HEADERS
        for _, address in getaddresses([str(value) for value in message.get_all(header, [])])
        if address
    )
    return IncomingMail(
        sender=str(message.get("From", "")),
        subject=str(message.get("Subject", "")),
        recipients=recipients,
        attachments=pdf_attachments(message),
        sent_at=sent_at(message.get("Date")),
    )
