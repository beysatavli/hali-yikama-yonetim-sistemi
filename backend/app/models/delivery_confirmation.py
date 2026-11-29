from datetime import datetime
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, ForeignKey, String, Text, UniqueConstraint, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class DeliveryConfirmation(Base):
    __tablename__ = "delivery_confirmations"
    __table_args__ = (
        UniqueConstraint("transport_task_id", "order_item_id", name="delivery_confirmations_task_item_unique"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    confirmation_code: Mapped[UUID] = mapped_column(Uuid, unique=True, server_default=text("gen_random_uuid()"))
    transport_task_id: Mapped[int] = mapped_column(ForeignKey("transport_tasks.id", ondelete="RESTRICT"))
    order_item_id: Mapped[int] = mapped_column(ForeignKey("order_items.id", ondelete="RESTRICT"))
    delivery_type: Mapped[str] = mapped_column(String(20))
    confirmation_method: Mapped[str] = mapped_column(String(30))
    recipient_name: Mapped[str] = mapped_column(String(150))
    recipient_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    proof_reference: Mapped[str] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("clock_timestamp()"))
