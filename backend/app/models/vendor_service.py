from datetime import datetime

from sqlalchemy import DateTime, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class VendorServiceModel(Base):
    __tablename__ = "vendor_services"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True
    )

    vendor_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    fabric_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    price_per_sqm: Mapped[float] = mapped_column(
        Numeric(8, 2),
        nullable=False
    )

    created_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        default=datetime.utcnow
    )