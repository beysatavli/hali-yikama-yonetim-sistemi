from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class CarpetMaintenanceReminder(Base):
    __tablename__ = "carpet_maintenance_reminders"
    __table_args__ = (
        ForeignKeyConstraint(
            ["carpet_id", "customer_id"], ["carpets.id", "carpets.customer_id"],
            ondelete="RESTRICT", name="carpet_maintenance_reminders_carpet_customer_fk",
        ),
        CheckConstraint("interval_months BETWEEN 1 AND 60", name="carpet_maintenance_reminders_interval_check"),
        UniqueConstraint("carpet_id", name="carpet_maintenance_reminders_carpet_unique"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    carpet_id: Mapped[int] = mapped_column(BigInteger)
    customer_id: Mapped[int] = mapped_column(BigInteger)
    interval_months: Mapped[int]
    next_reminder_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_notification_id: Mapped[int | None] = mapped_column(
        ForeignKey("user_notifications.id", ondelete="RESTRICT", name="carpet_maintenance_reminders_notification_fk"),
    )
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("clock_timestamp()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("clock_timestamp()"))
