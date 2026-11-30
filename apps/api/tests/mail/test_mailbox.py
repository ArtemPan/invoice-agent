from datetime import UTC, datetime

from invoice_agent.mail.mailbox import content_of, junk_folder, received_at, trash_folder


def test_finds_the_trash_folder_whatever_its_name() -> None:
    listing = [
        b'(\\HasNoChildren) "/" "INBOX"',
        b'(\\HasChildren \\Noselect) "/" "[Gmail]"',
        b'(\\HasNoChildren \\Trash) "/" "[Gmail]/Bin"',
    ]

    assert trash_folder(listing) == "[Gmail]/Bin"
    assert trash_folder(listing[:2]) is None


def test_finds_the_spam_folder_even_when_its_name_is_not_english() -> None:
    listing = [
        b'(\\HasNoChildren) "/" "INBOX"',
        b'(\\HasNoChildren \\Junk) "/" "[Gmail]/&BCEEPwQwBDw-"',
    ]

    assert junk_folder(listing) == "[Gmail]/&BCEEPwQwBDw-"


def test_takes_the_message_body_from_a_fetch_answer() -> None:
    assert content_of((b"1 (UID 7 RFC822 {5}", b"hello")) == b"hello"
    assert content_of(b")") is None


def test_reads_when_the_server_received_a_message() -> None:
    envelope = b'7 (UID 7 INTERNALDATE "30-Nov-2026 07:50:33 +0000" RFC822 {5}'

    assert received_at((envelope, b"hello")) == datetime(2026, 11, 30, 7, 50, 33, tzinfo=UTC)
    assert received_at(b")") is None
