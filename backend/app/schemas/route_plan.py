from datetime import datetime
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator


AppointmentId = Annotated[int, Field(gt=0, le=2**63 - 1, strict=True)]


class Coordinates(BaseModel):
    model_config = ConfigDict(extra="forbid")

    latitude: Annotated[float, Field(ge=-90, le=90, allow_inf_nan=False)]
    longitude: Annotated[float, Field(ge=-180, le=180, allow_inf_nan=False)]


class RoutePlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    appointment_ids: list[AppointmentId] = Field(min_length=1, max_length=25)
    origin: Coordinates
    starts_at: AwareDatetime
    speed_kmh: float = Field(default=30, ge=5, le=90, allow_inf_nan=False)
    stop_minutes: int = Field(default=10, ge=1, le=60, strict=True)

    @field_validator("appointment_ids")
    @classmethod
    def unique_appointments(cls, value: list[int]) -> list[int]:
        if len(set(value)) != len(value):
            raise ValueError("Her randevuyu bir kez seçin.")
        return value


class PlannedStop(BaseModel):
    appointment_id: int
    starts_at: datetime
    ends_at: datetime
    distance_km: float


class UnplannedStop(BaseModel):
    appointment_id: int
    reason: Literal["missing_coordinates", "not_confirmed", "time_window_unreachable"]


class RoutePlan(BaseModel):
    method: Literal["earliest_completion_straight_line"] = "earliest_completion_straight_line"
    total_distance_km: float
    stops: list[PlannedStop]
    unplanned: list[UnplannedStop]
