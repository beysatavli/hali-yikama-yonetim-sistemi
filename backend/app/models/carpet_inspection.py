from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger, Boolean, Computed, DateTime, ForeignKey, Numeric, Text,
    UniqueConstraint, func, text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class CarpetInspection(Base):
    __tablename__ = "carpet_inspections"
    __table_args__ = (
        UniqueConstraint("order_item_id", "version_number", name="carpet_inspections_item_version_unique"),
        UniqueConstraint("id", "order_item_id", name="carpet_inspections_id_item_unique"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_item_id: Mapped[int] = mapped_column(ForeignKey("order_items.id", ondelete="RESTRICT"), nullable=False)
    inspected_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    version_number: Mapped[int] = mapped_column(default=1, server_default=text("1"), nullable=False)
    carpet_type_id: Mapped[int] = mapped_column(ForeignKey("carpet_types.id", ondelete="RESTRICT"), nullable=False)
    length_m: Mapped[Decimal] = mapped_column(Numeric(8, 3), nullable=False)
    width_m: Mapped[Decimal] = mapped_column(Numeric(8, 3), nullable=False)
    sqm: Mapped[Decimal] = mapped_column(Numeric(16, 6), Computed("length_m * width_m", persisted=True))
    has_stains: Mapped[bool] = mapped_column(Boolean, nullable=False)
    condition_description: Mapped[str | None] = mapped_column(Text)
    inspection_note: Mapped[str | None] = mapped_column(Text)
    inspected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
