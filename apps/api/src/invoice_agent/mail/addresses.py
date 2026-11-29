import secrets

TOKEN_ALPHABET = "abcdefghijkmnpqrstuvwxyz23456789"
TOKEN_LENGTH = 10


def new_inbox_token() -> str:
    return "".join(secrets.choice(TOKEN_ALPHABET) for _ in range(TOKEN_LENGTH))


def inbox_address(mailbox: str, token: str) -> str:
    local, domain = mailbox.split("@")
    return f"{local}+{token}@{domain}"


def mailbox_key(local: str) -> str:
    return local.casefold().replace(".", "")


def tokens_for(mailbox: str, recipients: tuple[str, ...]) -> list[str]:
    local, domain = mailbox.casefold().split("@")
    tokens: list[str] = []
    for recipient in recipients:
        name, _, recipient_domain = recipient.casefold().partition("@")
        base, plus, token = name.partition("+")
        if plus and recipient_domain == domain and mailbox_key(base) == mailbox_key(local) and token not in tokens:
            tokens.append(token)
    return tokens
