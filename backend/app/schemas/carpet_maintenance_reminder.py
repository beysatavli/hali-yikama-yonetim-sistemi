from datetime import datetime, timezone

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator


class MaintenanceReminderWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    interval_months: int = Field(strict=True, ge=1, le=60)
    next_reminder_at: AwareDatetime | None = None

    @field_validator("next_reminder_at")
    @classmethod
    def date_must_be_in_future(cls, value: datetime | None) -> datetime | None:
        if value is not None and value <= datetime.now(timezone.utc):
            raise ValueError("İlk hatırlatma tarihi gelecekte olmalıdır.")
        return value


class MaintenanceReminderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    carpet_id: int
    interval_months: int
    next_reminder_at: datetime
    last_notification_id: int | None
    is_active: bool
    updated_at: datetime
