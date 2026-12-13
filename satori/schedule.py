"""Shared calendar arithmetic for workspace jobs."""

from datetime import UTC, datetime, timedelta
from typing import Protocol
from zoneinfo import ZoneInfo

JST = ZoneInfo("Asia/Tokyo")


class Schedule(Protocol):
    @property
    def cadence(self) -> str: ...

    weekday: int
    clock: str


def next_slot(settings: Schedule, now: datetime) -> datetime:
    local = now.astimezone(JST)
    hour, minute = map(int, settings.clock.split(":"))
    slot = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if settings.cadence == "weekly":
        slot += timedelta(days=(settings.weekday - slot.weekday()) % 7)
    if slot <= local:
        slot += timedelta(days=7 if settings.cadence == "weekly" else 1)
    return slot.astimezone(UTC)
