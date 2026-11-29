from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class TransportTask(Base):
    __tablename__ = "transport_tasks"
    __table_args__ = (
        ForeignKeyConstraint(["appointment_id", "vendor_id"], ["appointments.id", "appointments.vendor_id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(["staff_id", "vendor_id"], ["vendor_staff.id", "vendor_staff.vendor_id"], ondelete="RESTRICT"),
        ForeignKeyConstraint(["vehicle_id", "vendor_id"], ["vehicles.id", "vehicles.vendor_id"], ondelete="RESTRICT"),
        CheckConstraint("status IN ('assigned', 'in_progress', 'completed', 'cancelled')"),
        Index(
            "transport_tasks_one_per_appointment", "appointment_id", unique=True,
            postgresql_where=text("status <> 'cancelled'"),
            sqlite_where=text("status <> 'cancelled'"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    appointment_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    vendor_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    staff_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    vehicle_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    assigned_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="assigned")
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    notes: Mapped[str | None] = mapped_column(Text)


class TransportTaskStatusHistory(Base):
    """SQL 43 tetikleyicisinin yazdığı geçmiş; API yalnızca okur."""

    __tablename__ = "transport_task_status_history"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("transport_tasks.id", ondelete="RESTRICT"), nullable=False)
    old_status: Mapped[str | None] = mapped_column(String(20))
    new_status: Mapped[str] = mapped_column(String(20), nullable=False)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class PickupItemCount(Base):
    __tablename__ = "pickup_item_counts"
    __table_args__ = (CheckConstraint("picked_up_count > 0"),)

    task_id: Mapped[int] = mapped_column(ForeignKey("transport_tasks.id", ondelete="RESTRICT"), primary_key=True)
    picked_up_count: Mapped[int]
    recorded_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
