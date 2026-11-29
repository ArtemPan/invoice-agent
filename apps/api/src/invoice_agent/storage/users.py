import uuid
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from invoice_agent.accounts.users import User, UserKind
from invoice_agent.mail.addresses import new_inbox_token
from invoice_agent.storage.mappers import user_from_row
from invoice_agent.storage.tables import UserRow


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add_guest(self, expires_at: datetime) -> User:
        return await self._add(UserRow(kind=UserKind.GUEST, expires_at=expires_at))

    async def add_member(self, email: str, password_hash: str) -> User:
        return await self._add(UserRow(kind=UserKind.MEMBER, email=email, password_hash=password_hash))

    async def make_member(self, user_id: uuid.UUID, email: str, password_hash: str) -> User:
        row = await self._session.get_one(UserRow, user_id)
        row.kind = UserKind.MEMBER
        row.email = email
        row.password_hash = password_hash
        row.expires_at = None
        await self._session.flush()
        return user_from_row(row)

    async def get(self, user_id: uuid.UUID) -> User | None:
        row = await self._session.get(UserRow, user_id)
        return user_from_row(row) if row is not None else None

    async def email_exists(self, email: str) -> bool:
        return await self._session.scalar(select(UserRow.id).where(UserRow.email == email)) is not None

    async def find_credentials(self, email: str) -> tuple[User, str] | None:
        row = await self._session.scalar(select(UserRow).where(UserRow.email == email, UserRow.kind == UserKind.MEMBER))
        if row is None or row.password_hash is None:
            return None
        return user_from_row(row), row.password_hash

    async def inbox_token(self, user_id: uuid.UUID) -> str:
        row = await self._session.get_one(UserRow, user_id)
        if row.inbox_token is None:
            row.inbox_token = new_inbox_token()
            await self._session.flush()
        return row.inbox_token

    async def find_by_inbox_token(self, token: str) -> User | None:
        row = await self._session.scalar(select(UserRow).where(UserRow.inbox_token == token))
        return user_from_row(row) if row is not None else None

    async def delete_expired_guests(self, now: datetime) -> int:
        result = await self._session.execute(
            delete(UserRow).where(UserRow.kind == UserKind.GUEST, UserRow.expires_at < now).returning(UserRow.id)
        )
        return len(result.all())

    async def _add(self, row: UserRow) -> User:
        self._session.add(row)
        await self._session.flush()
        await self._session.refresh(row)
        return user_from_row(row)
