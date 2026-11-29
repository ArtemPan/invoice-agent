from email import message_from_bytes, policy
from email.message import EmailMessage

from invoice_agent.mail.messages import parse_mail
from tests.mail.support import mail


def test_reads_sender_subject_recipients_and_pdf_attachments() -> None:
    raw = mail(
        "Invoices <Invoice.Agent.Artem+abc@gmail.com>",
        attachments=[
            ("inv.pdf", b"%PDF-first", "application/pdf"),
            ("photo.jpg", b"jpeg", "image/jpeg"),
            ("second.PDF", b"%PDF-second", "application/octet-stream"),
        ],
    )

    parsed = parse_mail(raw)

    assert parsed.sender == "Accounts <accounts@northwind.example>"
    assert parsed.subject == "Invoice INV-1042"
    assert parsed.recipients == ("invoice.agent.artem+abc@gmail.com",)
    assert [(attachment.filename, attachment.content) for attachment in parsed.attachments] == [
        ("inv.pdf", b"%PDF-first"),
        ("second.PDF", b"%PDF-second"),
    ]


def test_finds_attachments_inside_a_forwarded_message_and_every_recipient_header() -> None:
    forwarded = EmailMessage()
    forwarded["Subject"] = "Fwd: invoice"
    forwarded["To"] = "me@example.com"
    forwarded["Cc"] = "invoice.agent.artem+cc@gmail.com"
    forwarded["Delivered-To"] = "invoice.agent.artem+delivered@gmail.com"
    forwarded.set_content("see below")
    original = message_from_bytes(mail("someone@example.com"), _class=EmailMessage, policy=policy.default)
    forwarded.add_attachment(original)

    parsed = parse_mail(forwarded.as_bytes())

    assert parsed.recipients == (
        "me@example.com",
        "invoice.agent.artem+cc@gmail.com",
        "invoice.agent.artem+delivered@gmail.com",
    )
    assert [attachment.content for attachment in parsed.attachments] == [b"%PDF-1.7 by email"]
