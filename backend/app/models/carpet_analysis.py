from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, ForeignKeyConstraint, JSON, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class CarpetAnalysis(Base):
    __tablename__ = "ai_analyses"
    __table_args__ = (ForeignKeyConstraint(["photo_id", "order_item_id"], ["carpet_photos.id", "carpet_photos.order_item_id"]),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_item_id: Mapped[int] = mapped_column(ForeignKey("order_items.id"))
    photo_id: Mapped[int] = mapped_column(BigInteger)
    requested_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    model_name: Mapped[str] = mapped_column(String(100))
    model_version: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(20))
    raw_result: Mapped[dict] = mapped_column(JSON().with_variant(JSONB(), "postgresql"), server_default=text("'{}'"))
    error_message: Mapped[str | None] = mapped_column(Text)
    analysed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
