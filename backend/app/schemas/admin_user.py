from datetime import datetime

from pydantic import BaseModel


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
