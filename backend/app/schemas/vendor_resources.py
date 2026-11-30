from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


StaffRoleCode = Literal["vendor_manager", "operations_staff", "courier", "quality_control"]
VehicleStatus = Literal["active", "maintenance", "inactive"]


def normalize_vehicle_plate(value):
    return "".join(value.split()).upper() if isinstance(value, str) else value


def trim_vehicle_description(value):
    return value.strip() if isinstance(value, str) else value


class StaffCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    user_id: int = Field(gt=0)
    roles: list[StaffRoleCode] = Field(min_length=1, max_length=4)

    @field_validator("roles")
    @classmethod
    def no_duplicate_roles(cls, value):
        if len(value) != len(set(value)):
            raise ValueError("Aynı görev iki kez gönderilemez.")
        return value


class StaffStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["active", "inactive", "left"]


class StaffRoleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role_code: StaffRoleCode


class StaffRoleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    staff_id: int
    role_code: str
    assigned_by: int
    assigned_at: datetime
    revoked_by: int | None
    revoked_at: datetime | None


class StaffRead(BaseModel):
    id: int
    vendor_id: int
    user_id: int
    full_name: str
    is_active: bool
    joined_at: datetime
    left_at: datetime | None
    roles: list[StaffRoleRead]


class VehicleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    license_plate: str = Field(min_length=4, max_length=20, pattern=r"^[A-Z0-9]{4,20}$")
    brand: str | None = Field(default=None, min_length=1, max_length=60)
    model: str | None = Field(default=None, min_length=1, max_length=60)
    capacity_sqm: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=3)
    status: VehicleStatus = "active"
    notes: str | None = None

    @field_validator("license_plate", mode="before")
    @classmethod
    def normalize_plate(cls, value):
        return normalize_vehicle_plate(value)

    @field_validator("brand", "model", mode="before")
    @classmethod
    def trim_description(cls, value):
        return trim_vehicle_description(value)


class VehicleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    license_plate: str | None = Field(default=None, min_length=4, max_length=20, pattern=r"^[A-Z0-9]{4,20}$")
    brand: str | None = Field(default=None, min_length=1, max_length=60)
    model: str | None = Field(default=None, min_length=1, max_length=60)
    capacity_sqm: Decimal | None = Field(default=None, gt=0, max_digits=10, decimal_places=3)
    status: VehicleStatus | None = None
    notes: str | None = None

    # Başka modele bağlanmış classmethod'u tekrar dekore etmeyin. Her modelin
    # doğrulayıcısı kendi sınıfına bağlanır; ortak dönüşüm sade fonksiyonlardadır.
    @field_validator("license_plate", mode="before")
    @classmethod
    def normalize_plate(cls, value):
        return normalize_vehicle_plate(value)

    @field_validator("brand", "model", mode="before")
    @classmethod
    def trim_description(cls, value):
        return trim_vehicle_description(value)

    @model_validator(mode="after")
    def valid_patch(self):
        if not self.model_fields_set:
            raise ValueError("En az bir alan belirtilmelidir.")
        for key in ("license_plate", "status"):
            if key in self.model_fields_set and getattr(self, key) is None:
                raise ValueError(f"{key} boş olamaz.")
        return self


class VehicleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vendor_id: int
    license_plate: str
    brand: str | None
    model: str | None
    capacity_sqm: Decimal | None
    status: VehicleStatus
    notes: str | None
    created_at: datetime
    updated_at: datetime
    deleted_at: datetime | None
