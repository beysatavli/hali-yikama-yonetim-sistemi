from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    FetchedValue,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Index,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class QuoteDecision(Base):
    __tablename__ = "quote_decisions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["quote_id", "order_id"], ["quotes.id", "quotes.order_id"],
            name="quote_decisions_quote_fk",
        ),
        ForeignKeyConstraint(
            ["order_id", "customer_id"], ["orders.id", "orders.customer_id"],
            name="quote_decisions_customer_fk",
        ),
        UniqueConstraint("quote_id", name="quote_decisions_quote_unique"),
        Index(
            "quote_decisions_one_acceptance",
            "order_id",
            unique=True,
            postgresql_where=text("decision = 'accepted'"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    quote_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    order_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    customer_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    decision: Mapped[str] = mapped_column(String(20), nullable=False)
    reason: Mapped[str | None] = mapped_column(Text)
    campaign_redemption_id: Mapped[int | None] = mapped_column(
        ForeignKey("campaign_redemptions.id", ondelete="RESTRICT"), unique=True,
    )
    total_amount: Mapped[Decimal] = mapped_column(Numeric(20, 2), server_default=FetchedValue(), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), server_default=FetchedValue(), nullable=False)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=FetchedValue(), nullable=False)
