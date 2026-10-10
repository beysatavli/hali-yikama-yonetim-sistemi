from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Stain(Base):
    __tablename__ = "stains"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    carpet_id: Mapped[int] = mapped_column(
        ForeignKey("carpets.id"),
        nullable=False
    )

    stain_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    region: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True
    )

    quantity: Mapped[int] = mapped_column(
        Integer,
        default=1,
        nullable=False
    )

    photo_url: Mapped[str | None] = mapped_column(
        String(500),
        nullable=True
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow
    )
    