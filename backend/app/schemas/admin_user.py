from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ManagedAccountRole = Literal["customer", "admin"]


class AdminUserRoleChange(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    assigned: bool = Field(strict=True)
    reason: str = Field(min_length=1, max_length=500)


class AdminUserRead(BaseModel):
    id: int
    full_name: str
    email: str | None
    is_active: bool
    roles: list[str]
    order_count: int


class AdminUserDetail(AdminUserRead):
    phone_number: str
    created_at: datetime


class AdminUserRole(BaseModel):
    code: str
    name: str


class AdminUserPage(BaseModel):
    items: list[AdminUserRead]
    role_options: list[AdminUserRole]
    offset: int
    limit: int
    has_more: bool
