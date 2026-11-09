from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class VendorStaff(Base):
    __tablename__ = "vendor_staff"
    __table_args__ = (
        UniqueConstraint("vendor_id", "user_id", name="vendor_staff_vendor_user_unique"),
        UniqueConstraint("id", "vendor_id", name="vendor_staff_id_vendor_unique"),
        CheckConstraint(
            "left_at IS NULL OR (left_at >= joined_at AND is_active = FALSE)",
            name="vendor_staff_departure_check",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    vendor_id: Mapped[int] = mapped_column(
        ForeignKey("vendors.id", ondelete="RESTRICT"), nullable=False
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    left_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class VendorStaffRole(Base):
    __tablename__ = "vendor_staff_roles"
    __table_args__ = (
        CheckConstraint(
            "role_code IN ('vendor_owner', 'vendor_manager', 'operations_staff', 'courier', 'quality_control')",
            name="vendor_staff_roles_code_check",
        ),
        CheckConstraint(
            "(revoked_at IS NULL AND revoked_by IS NULL) OR "
            "(revoked_at IS NOT NULL AND revoked_by IS NOT NULL AND revoked_at >= assigned_at)",
            name="vendor_staff_roles_revoked_check",
        ),
        Index(
            "vendor_staff_roles_active_unique",
            "staff_id",
            "role_code",
            unique=True,
            postgresql_where=text("revoked_at IS NULL"),
            sqlite_where=text("revoked_at IS NULL"),
        ),
        Index("vendor_staff_roles_role_idx", "role_code"),
        Index("vendor_staff_roles_assigner_idx", "assigned_by"),
        Index("vendor_staff_roles_revoker_idx", "revoked_by"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    staff_id: Mapped[int] = mapped_column(
        ForeignKey("vendor_staff.id", ondelete="RESTRICT"), nullable=False
    )
    role_code: Mapped[str] = mapped_column(
        ForeignKey("roles.code", ondelete="RESTRICT"), nullable=False
    )
    assigned_by: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    revoked_by: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT")
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
