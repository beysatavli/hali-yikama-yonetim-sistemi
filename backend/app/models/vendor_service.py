from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Numeric, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.carpet_type import CarpetType  # noqa: F401


class VendorServiceModel(Base):
    __tablename__ = "vendor_carpet_prices"
    __table_args__ = (UniqueConstraint("vendor_id", "carpet_type_id", name="vendor_carpet_prices_unique"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    vendor_id: Mapped[int] = mapped_column(ForeignKey("vendors.id", ondelete="RESTRICT"), nullable=False)
    carpet_type_id: Mapped[int] = mapped_column(ForeignKey("carpet_types.id", ondelete="RESTRICT"), nullable=False)
    price_per_sqm: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
