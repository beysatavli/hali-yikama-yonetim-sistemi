from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Carpet(Base):
    __tablename__ = "carpets"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    customer_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False
    )

    photo_url: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    fabric_type: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    length_m: Mapped[float | None] = mapped_column(
        Numeric(6, 2),
        nullable=True
    )

    width_m: Mapped[float | None] = mapped_column(
        Numeric(6, 2),
        nullable=True
    )

    sqm: Mapped[float | None] = mapped_column(
        Numeric(6, 2),
        nullable=True
    )

    quantity: Mapped[int] = mapped_column(
        Integer,
        default=1
    )

    color: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    stain_description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    condition_description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    is_user_overridden: Mapped[bool] = mapped_column(
        Boolean,
        default=False
    )

    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow
    )
