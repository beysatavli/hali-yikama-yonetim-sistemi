from datetime import datetime

from sqlalchemy import (
    BigInteger, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint,
    Integer, String, Text, UniqueConstraint, func, text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class CarpetStain(Base):
    __tablename__ = "carpet_stains"
    __table_args__ = (
        ForeignKeyConstraint(
            ["inspection_id", "order_item_id"],
            ["carpet_inspections.id", "carpet_inspections.order_item_id"],
            ondelete="RESTRICT", name="carpet_stains_inspection_fk",
        ),
        ForeignKeyConstraint(
            ["supersedes_id", "order_item_id"],
            ["carpet_stains.id", "carpet_stains.order_item_id"],
            ondelete="RESTRICT", name="carpet_stains_supersedes_fk",
        ),
        UniqueConstraint("id", "order_item_id", name="carpet_stains_id_item_unique"),
        UniqueConstraint("supersedes_id", name="carpet_stains_supersedes_unique"),
        CheckConstraint("quantity > 0", name="carpet_stains_quantity_check"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_item_id: Mapped[int] = mapped_column(ForeignKey("order_items.id", ondelete="RESTRICT"), nullable=False)
    stain_type_id: Mapped[int] = mapped_column(ForeignKey("stain_types.id", ondelete="RESTRICT"), nullable=False)
    reported_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    source: Mapped[str] = mapped_column(String(20), nullable=False)
    inspection_id: Mapped[int | None] = mapped_column(BigInteger)
    supersedes_id: Mapped[int | None] = mapped_column(BigInteger)
    custom_type_name: Mapped[str | None] = mapped_column(String(150))
    quantity: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"), nullable=False)
    severity: Mapped[str | None] = mapped_column(String(20))
    position_description: Mapped[str | None] = mapped_column(Text)
    age_description: Mapped[str | None] = mapped_column(Text)
    previous_treatment: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
