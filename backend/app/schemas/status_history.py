from datetime import datetime

from pydantic import BaseModel


class StatusHistoryEntry(BaseModel):
    id: int
    old_status: str | None
    new_status: str
    changed_at: datetime


class StatusHistoryPage(BaseModel):
    items: list[StatusHistoryEntry]
    offset: int
    limit: int
    has_more: bool
