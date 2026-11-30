from dataclasses import dataclass


@dataclass(frozen=True)
class ChatLimits:
    guest_daily: int = 20
    member_daily: int = 50
    daily_cap: int = 500
