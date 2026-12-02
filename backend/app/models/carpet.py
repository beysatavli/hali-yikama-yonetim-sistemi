from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, Computed, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.carpet_type import CarpetType  # noqa: F401


class Carpet(Base):
    __tablename__ = "carpets"
    __table_args__ = (UniqueConstraint("id", "customer_id", name="carpets_id_customer_unique"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    customer_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    carpet_type_id: Mapped[int | None] = mapped_column(
        ForeignKey("carpet_types.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    color: Mapped[str | None] = mapped_column(String(100))
    texture: Mapped[str | None] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(Text)
    has_stains: Mapped[bool | None] = mapped_column(Boolean)
    length_m: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    width_m: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    sqm: Mapped[Decimal | None] = mapped_column(
        Numeric(16, 6), Computed("length_m * width_m", persisted=True)
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
