from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator


AppointmentType = Literal["pickup", "delivery", "return"]
AppointmentStatus = Literal["requested", "confirmed", "completed", "cancelled", "rejected"]


class TimeSlotCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slot_type: AppointmentType
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    max_appointments: int = Field(gt=0)
    notes: str | None = None

    @model_validator(mode="after")
    def valid_window(self):
        if self.ends_at <= self.starts_at:
            raise ValueError("Bitiş zamanı başlangıçtan sonra olmalıdır.")
        return self


class TimeSlotUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_appointments: int | None = Field(default=None, gt=0)
    is_active: bool | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def valid_patch(self):
        if not self.model_fields_set:
            raise ValueError("En az bir alan belirtilmelidir.")
        for field in ("max_appointments", "is_active"):
            if field in self.model_fields_set and getattr(self, field) is None:
                raise ValueError(f"{field} boş olamaz.")
        return self


class TimeSlotRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vendor_id: int
    slot_type: AppointmentType
    starts_at: datetime
    ends_at: datetime
    max_appointments: int
    is_active: bool
    notes: str | None


class TimeSlotAvailability(BaseModel):
    id: int
    vendor_id: int
    slot_type: AppointmentType
    starts_at: datetime
    ends_at: datetime
    max_appointments: int
    is_active: bool
    remaining_capacity: int


class AppointmentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    order_id: int = Field(gt=0)
    appointment_type: AppointmentType
    time_slot_id: int = Field(gt=0)
    address_id: int | None = Field(default=None, gt=0)
    notes: str | None = None


class AppointmentStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["confirmed", "rejected", "cancelled"]


class AppointmentReschedule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    time_slot_id: int = Field(gt=0)
    notes: str | None = None


class AppointmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    vendor_id: int
    time_slot_id: int
    address_id: int
    appointment_type: AppointmentType
    proposal_source: Literal["customer", "vendor"]
    requested_by: int
    confirmed_by: int | None
    confirmed_at: datetime | None
    status: AppointmentStatus
    notes: str | None
    created_at: datetime
    updated_at: datetime
