from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger, Boolean, DateTime, ForeignKey, ForeignKeyConstraint, Integer, JSON, Numeric, String, Text,
    UniqueConstraint, func, text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class CarpetAnalysis(Base):
    __tablename__ = "ai_analyses"
    __table_args__ = (
        ForeignKeyConstraint(["photo_id", "order_item_id"], ["carpet_photos.id", "carpet_photos.order_item_id"]),
        ForeignKeyConstraint(["photo_id", "carpet_id"], ["carpet_photos.id", "carpet_photos.carpet_id"]),
        UniqueConstraint("id", "carpet_id", name="ai_analyses_id_carpet_unique"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_item_id: Mapped[int | None] = mapped_column(ForeignKey("order_items.id"))
    carpet_id: Mapped[int] = mapped_column(ForeignKey("carpets.id"))
    photo_id: Mapped[int] = mapped_column(BigInteger)
    requested_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    model_name: Mapped[str] = mapped_column(String(100))
    model_version: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(20))
    raw_result: Mapped[dict] = mapped_column(JSON().with_variant(JSONB(), "postgresql"), server_default=text("'{}'"))
    error_message: Mapped[str | None] = mapped_column(Text)
    analysed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CarpetProfileVersion(Base):
    __tablename__ = "carpet_profile_versions"
    __table_args__ = (
        ForeignKeyConstraint(["carpet_id", "customer_id"], ["carpets.id", "carpets.customer_id"]),
        ForeignKeyConstraint(["source_ai_analysis_id", "carpet_id"], ["ai_analyses.id", "ai_analyses.carpet_id"]),
        UniqueConstraint("carpet_id", "version_number", name="carpet_profile_versions_number_unique"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    carpet_id: Mapped[int] = mapped_column(BigInteger)
    customer_id: Mapped[int] = mapped_column(BigInteger)
    version_number: Mapped[int] = mapped_column(Integer)
    source_ai_analysis_id: Mapped[int | None] = mapped_column(BigInteger)
    saved_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(100))
    carpet_type_id: Mapped[int | None] = mapped_column(ForeignKey("carpet_types.id"))
    color: Mapped[str | None] = mapped_column(String(100))
    description: Mapped[str | None] = mapped_column(Text)
    length_m: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    width_m: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    has_stains: Mapped[bool | None] = mapped_column(Boolean)
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())
