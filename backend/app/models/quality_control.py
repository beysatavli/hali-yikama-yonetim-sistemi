from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class QualityControlRecord(Base):
    __tablename__ = "quality_control_records"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_item_id: Mapped[int] = mapped_column(ForeignKey("order_items.id", ondelete="RESTRICT"))
    checked_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    overall_result: Mapped[str] = mapped_column(String(20))
    stain_result: Mapped[str] = mapped_column(String(20), server_default="not_applicable")
    odor_result: Mapped[str] = mapped_column(String(20))
    moisture_result: Mapped[str] = mapped_column(String(20))
    physical_condition_result: Mapped[str] = mapped_column(String(20))
    fringe_result: Mapped[str] = mapped_column(String(20), server_default="not_applicable")
    extra_services_verified: Mapped[bool] = mapped_column(server_default=text("false"))
    notes: Mapped[str | None] = mapped_column(Text)
    rework_reason: Mapped[str | None] = mapped_column(Text)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("clock_timestamp()"))
