from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, ForeignKeyConstraint, Index, String, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Appointment(Base):
    __tablename__ = "appointments"
    __table_args__ = (
        ForeignKeyConstraint(["order_id", "vendor_id"], ["orders.id", "orders.vendor_id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(
            ["time_slot_id", "vendor_id", "appointment_type"],
            ["vendor_time_slots.id", "vendor_time_slots.vendor_id", "vendor_time_slots.slot_type"],
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["address_id", "order_id", "appointment_type"],
            ["order_addresses.id", "order_addresses.order_id", "order_addresses.address_type"],
            ondelete="RESTRICT",
        ),
        UniqueConstraint("id", "vendor_id", name="appointments_id_vendor_unique"),
        Index(
            "appointments_one_per_order_type", "order_id", "appointment_type", unique=True,
            postgresql_where=text("status IN ('requested', 'confirmed', 'completed')"),
            sqlite_where=text("status IN ('requested', 'confirmed', 'completed')"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    vendor_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    time_slot_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    address_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    appointment_type: Mapped[str] = mapped_column(String(20), nullable=False)
    proposal_source: Mapped[str] = mapped_column(String(20), nullable=False, server_default="customer")
    requested_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    confirmed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="requested")
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
