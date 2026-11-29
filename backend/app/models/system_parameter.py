from datetime import datetime

from pydantic import JsonValue
from sqlalchemy import BigInteger, DateTime, ForeignKey, JSON, String, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SystemParameter(Base):
    __tablename__ = "system_parameters"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    parameter_key: Mapped[str] = mapped_column(String(100), unique=True)
    parameter_value: Mapped[JsonValue] = mapped_column(JSON().with_variant(JSONB(), "postgresql"), nullable=False)
    value_type: Mapped[str] = mapped_column(String(20))
    category: Mapped[str] = mapped_column(String(60), server_default=text("'general'"))
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    updated_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("clock_timestamp()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("clock_timestamp()"))
