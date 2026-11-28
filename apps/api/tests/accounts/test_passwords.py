from invoice_agent.accounts.tokens import new_token, token_digest
from tests.doubles import fast_passwords


async def test_verifies_the_password_it_hashed() -> None:
    passwords = fast_passwords()

    password_hash = await passwords.hash("correct horse battery staple")

    assert password_hash.startswith("$argon2id$")
    assert await passwords.verify(password_hash, "correct horse battery staple")
    assert not await passwords.verify(password_hash, "Correct horse battery staple")


async def test_never_accepts_a_password_without_a_stored_hash() -> None:
    passwords = fast_passwords()

    assert not await passwords.verify(None, "a password nobody types, verified when the email is unknown")
    assert not await passwords.verify("not an argon2 hash", "anything")


def test_tokens_are_random_and_stored_only_as_a_digest() -> None:
    first, second = new_token(), new_token()

    assert first != second
    assert len(first) >= 43
    assert token_digest(first) == token_digest(first)
    assert token_digest(first) != first
    assert len(token_digest(first)) == 64
