from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class OrderItemExtraService(Base):
    __tablename__ = "order_item_extra_services"
    __table_args__ = (UniqueConstraint("order_item_id", "extra_service_id", name="order_item_extra_services_unique"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_item_id: Mapped[int] = mapped_column(ForeignKey("order_items.id", ondelete="RESTRICT"), nullable=False)
    extra_service_id: Mapped[int] = mapped_column(ForeignKey("extra_services.id", ondelete="RESTRICT"), nullable=False)
    customer_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
