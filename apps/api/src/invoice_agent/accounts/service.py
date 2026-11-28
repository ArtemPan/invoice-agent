from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from invoice_agent.accounts.errors import EmailTaken, InvalidCredentials, TooManyAttempts
from invoice_agent.accounts.passwords import Passwords
from invoice_agent.accounts.tokens import new_token, token_digest
from invoice_agent.accounts.users import SHOWCASE_USER_ID, User, UserKind, normalise_email
from invoice_agent.clock import utc_now
from invoice_agent.storage.documents import DocumentRepository
from invoice_agent.storage.logins import FailedLoginRepository
from invoice_agent.storage.sessions import SessionRepository
from invoice_agent.storage.users import UserRepository

MEMBER_SESSION = timedelta(days=30)
GUEST_LIFETIME = timedelta(days=7)
LOCKOUT_WINDOW = timedelta(minutes=15)
LOCKOUT_ATTEMPTS = 10


@dataclass(frozen=True)
class SignedIn:
    user: User
    token: str
    expires_at: datetime


class AccountService:
    def __init__(self, session: AsyncSession, passwords: Passwords, clock: Callable[[], datetime] = utc_now) -> None:
        self._session = session
        self._passwords = passwords
        self._clock = clock
        self._users = UserRepository(session)
        self._sessions = SessionRepository(session)
        self._failed_logins = FailedLoginRepository(session)
        self._documents = DocumentRepository(session)

    async def start_guest(self) -> SignedIn:
        expires_at = self._clock() + GUEST_LIFETIME
        user = await self._users.add_guest(expires_at)
        await self._documents.copy_samples(SHOWCASE_USER_ID, user.id)
        signed_in = await self._open_session(user, expires_at)
        await self._session.commit()
        return signed_in

    async def register(self, email: str, password: str, current: User | None = None) -> SignedIn:
        email = normalise_email(email)
        if await self._users.email_exists(email):
            raise EmailTaken(email)
        password_hash = await self._passwords.hash(password)
        try:
            if current is not None and current.kind is UserKind.GUEST:
                await self._sessions.delete_for_user(current.id)
                user = await self._users.make_member(current.id, email, password_hash)
            else:
                user = await self._users.add_member(email, password_hash)
            signed_in = await self._open_session(user, self._clock() + MEMBER_SESSION)
            await self._session.commit()
        except IntegrityError as error:
            await self._session.rollback()
            raise EmailTaken(email) from error
        return signed_in

    async def sign_in(self, email: str, password: str) -> SignedIn:
        email = normalise_email(email)
        now = self._clock()
        if await self._failed_logins.count_since(email, now - LOCKOUT_WINDOW) >= LOCKOUT_ATTEMPTS:
            raise TooManyAttempts(int(LOCKOUT_WINDOW.total_seconds() // 60))

        credentials = await self._users.find_credentials(email)
        verified = await self._passwords.verify(credentials[1] if credentials is not None else None, password)
        if credentials is None or not verified:
            await self._failed_logins.add(email, now)
            await self._session.commit()
            raise InvalidCredentials()

        signed_in = await self._open_session(credentials[0], now + MEMBER_SESSION)
        await self._session.commit()
        return signed_in

    async def sign_out(self, token: str) -> None:
        await self._sessions.delete(token_digest(token))
        await self._session.commit()

    async def authenticate(self, token: str) -> User | None:
        return await self._sessions.find_user(token_digest(token), self._clock())

    async def _open_session(self, user: User, expires_at: datetime) -> SignedIn:
        token = new_token()
        await self._sessions.add(token_digest(token), user.id, expires_at)
        return SignedIn(user, token, expires_at)
