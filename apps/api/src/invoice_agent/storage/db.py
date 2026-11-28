from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine

ASYNCPG_SCHEME = "postgresql+asyncpg"
PLAIN_SCHEMES = {"postgres", "postgresql"}
LIBPQ_ONLY_OPTIONS = {"channel_binding"}


def asyncpg_url(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme not in PLAIN_SCHEMES:
        return url
    options = [
        ("ssl" if key == "sslmode" else key, value)
        for key, value in parse_qsl(parts.query)
        if key not in LIBPQ_ONLY_OPTIONS
    ]
    return urlunsplit(parts._replace(scheme=ASYNCPG_SCHEME, query=urlencode(options)))


def create_engine(database_url: str) -> AsyncEngine:
    return create_async_engine(database_url, pool_pre_ping=True)


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)
