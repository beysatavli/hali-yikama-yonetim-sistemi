from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Computed,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Numeric,
    String,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class QuoteItem(Base):
    __tablename__ = "quote_items"
    __table_args__ = (
        ForeignKeyConstraint(
            ["quote_id", "order_id"], ["quotes.id", "quotes.order_id"],
            name="quote_items_quote_fk",
        ),
        ForeignKeyConstraint(
            ["order_item_id", "order_id"], ["order_items.id", "order_items.order_id"],
            name="quote_items_order_item_fk",
        ),
        ForeignKeyConstraint(
            ["inspection_id", "order_item_id"],
            ["carpet_inspections.id", "carpet_inspections.order_item_id"],
            name="quote_items_inspection_fk",
        ),
        ForeignKeyConstraint(
            ["extra_service_id"], ["extra_services.id"], ondelete="RESTRICT",
            name="quote_items_extra_service_fk",
        ),
        Index(
            "quote_items_washing_unique", "quote_id", "order_item_id", unique=True,
            postgresql_where=text("line_type = 'washing'"),
        ),
        Index(
            "quote_items_extra_service_unique", "quote_id", "order_item_id", "extra_service_id",
            unique=True, postgresql_where=text("line_type = 'extra_service'"),
        ),
        Index(
            "quote_items_order_fee_unique", "quote_id", "line_type", unique=True,
            postgresql_where=text("order_item_id IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    quote_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    order_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    order_item_id: Mapped[int | None] = mapped_column(BigInteger)
    inspection_id: Mapped[int | None] = mapped_column(BigInteger)
    extra_service_id: Mapped[int | None] = mapped_column(BigInteger)
    line_type: Mapped[str] = mapped_column(String(30), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    pricing_unit: Mapped[str] = mapped_column(String(20), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    line_total: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), Computed("ROUND(quantity * unit_price, 2)", persisted=True)
    )
    carpet_type_name: Mapped[str | None] = mapped_column(String(100))
    length_m: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    width_m: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    sqm: Mapped[Decimal | None] = mapped_column(
        Numeric(16, 6), Computed("length_m * width_m", persisted=True)
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("CURRENT_TIMESTAMP"), nullable=False)
