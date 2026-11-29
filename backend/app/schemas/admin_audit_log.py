from datetime import datetime
from typing import Annotated
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, JsonValue, StringConstraints, model_validator


LogId = Annotated[int, Field(gt=0, le=2**63 - 1)]
LogType = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,59}$")]


class AdminAuditLogQuery(BaseModel):
    actor_user_id: LogId | None = None
    action_type: LogType | None = None
    resource_type: LogType | None = None
    resource_id: LogId | None = None
    request_id: UUID | None = None
    occurred_from: AwareDatetime | None = None
    occurred_before: AwareDatetime | None = None
    offset: int = Field(default=0, ge=0, le=2**63 - 1)
    limit: int = Field(default=25, ge=1, le=100)

    @model_validator(mode="after")
    def validate_window(self):
        if self.occurred_from is not None and self.occurred_before is not None:
            if self.occurred_from >= self.occurred_before:
                raise ValueError("Başlangıç zamanı bitiş zamanından önce olmalıdır.")
        return self


class AdminAuditLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor_user_id: int
    action_type: str
    resource_type: str
    resource_id: int
    summary: str
    details: dict[str, JsonValue]
    request_id: UUID | None
    occurred_at: datetime


class AdminAuditLogPage(BaseModel):
    items: list[AdminAuditLogRead]
    has_more: bool
