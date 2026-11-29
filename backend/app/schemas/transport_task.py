from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TransportTaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    appointment_id: int = Field(gt=0)
    # vendor_staff.id; users.id değildir.
    staff_id: int = Field(gt=0)
    vehicle_id: int = Field(gt=0)
    notes: str | None = None


class TransportTaskStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["in_progress", "completed", "cancelled"]


class PickupCompletionWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    picked_up_count: int = Field(strict=True, ge=0, le=2**31 - 1)


class PickupCountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    picked_up_count: int
    recorded_by: int
    recorded_at: datetime


class TransportTaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    appointment_id: int
    vendor_id: int
    staff_id: int
    vehicle_id: int
    assigned_by: int
    status: Literal["assigned", "in_progress", "completed", "cancelled"]
    assigned_at: datetime
    notes: str | None


class PickupCompletionRead(TransportTaskRead):
    pickup_count: PickupCountRead | None = None


class TransportTaskHistoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    old_status: Literal["assigned", "in_progress", "completed", "cancelled"] | None
    new_status: Literal["assigned", "in_progress", "completed", "cancelled"]
    changed_at: datetime
