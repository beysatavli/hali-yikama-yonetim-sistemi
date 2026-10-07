from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Vendor(Base):
    __tablename__ = "vendors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)

    user_id: Mapped[int] = mapped_column(
        Integer,
        unique=True,
        nullable=False
    )

    company_name: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    address: Mapped[str] = mapped_column(
        String,
        nullable=False
    )

    latitude: Mapped[float] = mapped_column(
        Numeric(10, 8),
        nullable=False
    )

    longitude: Mapped[float] = mapped_column(
        Numeric(11, 8),
        nullable=False
    )

    rating: Mapped[float] = mapped_column(
        Numeric(2, 1),
        default=0.0
    )

    commission_rate: Mapped[float] = mapped_column(
        Numeric(4, 2),
        default=15.00
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True
    )

    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow
    )