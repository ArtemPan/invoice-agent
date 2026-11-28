from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from invoice_agent.accounts.users import User, UserKind
from invoice_agent.clock import utc_now
from invoice_agent.invoices.errors import DemoLimitReached, UploadLimitReached
from invoice_agent.storage.documents import DocumentRepository

DAY = timedelta(days=1)


@dataclass(frozen=True)
class UploadLimits:
    guest_total: int = 3
    member_daily: int = 20
    daily_cap: int = 300


@dataclass(frozen=True)
class Allowance:
    used: int
    limit: int | None

    @property
    def exhausted(self) -> bool:
        return self.limit is not None and self.used >= self.limit


class UploadPolicy:
    def __init__(
        self,
        documents: DocumentRepository,
        limits: UploadLimits,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._documents = documents
        self._limits = limits
        self._clock = clock

    async def allowance(self, user: User) -> Allowance:
        match user.kind:
            case UserKind.GUEST:
                used = await self._documents.count_uploads(owner_id=user.id)
                return Allowance(used, self._limits.guest_total)
            case UserKind.MEMBER:
                used = await self._documents.count_uploads(owner_id=user.id, since=self._clock() - DAY)
                return Allowance(used, self._limits.member_daily)
            case UserKind.SYSTEM:
                return Allowance(0, None)

    async def check(self, user: User) -> None:
        if user.kind is UserKind.SYSTEM:
            return
        if (await self.allowance(user)).exhausted:
            raise UploadLimitReached(self._explain(user))
        if await self._documents.count_uploads(since=self._clock() - DAY) >= self._limits.daily_cap:
            raise DemoLimitReached()

    def _explain(self, user: User) -> str:
        if user.kind is UserKind.GUEST:
            return f"guests can upload {self._limits.guest_total} documents, create an account to upload more"
        return f"you have uploaded {self._limits.member_daily} documents in the last 24 hours, try again later"
