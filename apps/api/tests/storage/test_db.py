import pytest

from invoice_agent.storage.db import asyncpg_url


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (
            "postgresql://app:secret@ep-quiet.eu-central-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require",
            "postgresql+asyncpg://app:secret@ep-quiet.eu-central-1.aws.neon.tech/neondb?ssl=require",
        ),
        ("postgres://app:secret@db:5432/app", "postgresql+asyncpg://app:secret@db:5432/app"),
        (
            "postgresql+asyncpg://invoice:invoice@localhost:5433/x",
            "postgresql+asyncpg://invoice:invoice@localhost:5433/x",
        ),
    ],
)
def test_turns_hosting_urls_into_asyncpg_urls(given: str, expected: str) -> None:
    assert asyncpg_url(given) == expected
