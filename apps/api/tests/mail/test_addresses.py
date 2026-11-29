from invoice_agent.mail.addresses import TOKEN_ALPHABET, TOKEN_LENGTH, inbox_address, new_inbox_token, tokens_for

MAILBOX = "invoice.agent.artem@gmail.com"


def test_gives_every_user_an_address_on_the_shared_mailbox() -> None:
    assert inbox_address(MAILBOX, "k7f2m9q4xz") == "invoice.agent.artem+k7f2m9q4xz@gmail.com"


def test_tokens_are_random_and_easy_to_read() -> None:
    tokens = {new_inbox_token() for _ in range(50)}

    assert len(tokens) == 50
    assert all(len(token) == TOKEN_LENGTH and set(token) <= set(TOKEN_ALPHABET) for token in tokens)


def test_finds_tokens_the_way_gmail_delivers_them() -> None:
    recipients = (
        "invoiceagentartem+first@gmail.com",
        "INVOICE.AGENT.ARTEM+SECOND@GMAIL.COM",
        "invoice.agent.artem+first@gmail.com",
        "invoice.agent.artem@gmail.com",
        "someone+else@gmail.com",
        "invoice.agent.artem+other@example.com",
    )

    assert tokens_for(MAILBOX, recipients) == ["first", "second"]
