from datetime import datetime
from decimal import Decimal
import uuid

from sqlalchemy import (
    BigInteger, Boolean, Computed, DateTime, ForeignKey, ForeignKeyConstraint,
    Numeric, String, Text, UniqueConstraint, Uuid, func, text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class OrderItem(Base):
    __tablename__ = "order_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["order_id", "customer_id"], ["orders.id", "orders.customer_id"],
            ondelete="RESTRICT", name="order_items_order_customer_fk",
        ),
        ForeignKeyConstraint(
            ["carpet_id", "customer_id"], ["carpets.id", "carpets.customer_id"],
            ondelete="RESTRICT", name="order_items_carpet_customer_fk",
        ),
        ForeignKeyConstraint(
            ["declared_carpet_type_id"], ["carpet_types.id"],
            ondelete="RESTRICT", name="order_items_declared_type_fk",
        ),
        UniqueConstraint("order_id", "carpet_id", name="order_items_order_carpet_unique"),
        UniqueConstraint("id", "order_id", name="order_items_id_order_unique"),
        UniqueConstraint("id", "carpet_id", name="order_items_id_carpet_unique"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    carpet_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    customer_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    tracking_code: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), unique=True, nullable=False, server_default=text("gen_random_uuid()")
    )
    declared_name: Mapped[str] = mapped_column(String(100), nullable=False)
    declared_carpet_type_id: Mapped[int | None] = mapped_column(BigInteger)
    declared_color: Mapped[str | None] = mapped_column(String(100))
    declared_length_m: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    declared_width_m: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    declared_sqm: Mapped[Decimal | None] = mapped_column(
        Numeric(16, 6), Computed("declared_length_m * declared_width_m", persisted=True)
    )
    declared_has_stains: Mapped[bool | None] = mapped_column(Boolean)
    stain_treatment_requested: Mapped[bool] = mapped_column(server_default=text("false"))
    declared_condition_description: Mapped[str | None] = mapped_column(Text)
    customer_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    order = relationship("Order", back_populates="items")
    extra_service_requests = relationship("OrderItemExtraService", order_by="OrderItemExtraService.id")
