from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, String, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class NotificationTemplate(Base):
    __tablename__ = "notification_templates"
    __table_args__ = (
        UniqueConstraint("template_key", "channel", "locale", name="notification_templates_key_channel_locale_unique"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    template_key: Mapped[str] = mapped_column(String(80))
    notification_type: Mapped[str] = mapped_column(String(30))
    channel: Mapped[str] = mapped_column(String(20))
    locale: Mapped[str] = mapped_column(String(10), server_default=text("'tr-TR'"))
    title_template: Mapped[str | None] = mapped_column(String(200))
    body_template: Mapped[str] = mapped_column(Text)
    provider_template_reference: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
