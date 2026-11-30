from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class UserNotificationChannel(Base):
    __tablename__ = "user_notification_channels"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    channel: Mapped[str] = mapped_column(String(20), primary_key=True)
    destination: Mapped[str | None] = mapped_column(String(2048))
    revision: Mapped[UUID] = mapped_column(Uuid, server_default=text("gen_random_uuid()"))


class NotificationDelivery(Base):
    __tablename__ = "notification_deliveries"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    notification_id: Mapped[int] = mapped_column(ForeignKey("user_notifications.id"))
    channel: Mapped[str] = mapped_column(String(20))
    channel_revision: Mapped[UUID] = mapped_column(Uuid)
    delivery_key: Mapped[UUID] = mapped_column(Uuid, server_default=text("gen_random_uuid()"))
    title_template: Mapped[str | None] = mapped_column(String(200))
    body_template: Mapped[str | None] = mapped_column(Text)
    provider_template_reference: Mapped[str | None] = mapped_column(String(255))
    status: Mapped[str] = mapped_column(String(20), server_default=text("'pending'"))
    send_attempts: Mapped[int] = mapped_column(server_default=text("0"))
    receipt_attempts: Mapped[int] = mapped_column(server_default=text("0"))
    next_attempt_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("clock_timestamp()"),
    )
    lease_token: Mapped[UUID | None] = mapped_column(Uuid)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error_code: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("clock_timestamp()"))
