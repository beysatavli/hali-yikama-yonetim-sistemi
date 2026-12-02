from datetime import datetime

from sqlalchemy import (
    BigInteger, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint,
    Integer, String, Text, UniqueConstraint, func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class MediaFile(Base):
    __tablename__ = "media_files"
    __table_args__ = (
        UniqueConstraint("storage_bucket", "storage_key", name="media_files_storage_unique"),
        CheckConstraint("size_bytes > 0", name="media_files_size_check"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    storage_bucket: Mapped[str] = mapped_column(String(100))
    storage_key: Mapped[str] = mapped_column(Text)
    original_name: Mapped[str] = mapped_column(String(255))
    mime_type: Mapped[str] = mapped_column(String(100))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    width_px: Mapped[int | None] = mapped_column(Integer)
    height_px: Mapped[int | None] = mapped_column(Integer)
    sha256: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CarpetPhoto(Base):
    __tablename__ = "carpet_photos"
    __table_args__ = (
        ForeignKeyConstraint(
            ["order_item_id", "carpet_id"], ["order_items.id", "order_items.carpet_id"],
            ondelete="RESTRICT", name="carpet_photos_item_carpet_fk",
        ),
        ForeignKeyConstraint(
            ["inspection_id", "order_item_id"],
            ["carpet_inspections.id", "carpet_inspections.order_item_id"],
            ondelete="RESTRICT", name="carpet_photos_inspection_fk",
        ),
        UniqueConstraint("id", "order_item_id", name="carpet_photos_id_item_unique"),
        UniqueConstraint("id", "carpet_id", name="carpet_photos_id_carpet_unique"),
        UniqueConstraint("order_item_id", "media_file_id", "phase", name="carpet_photos_file_phase_unique"),
        CheckConstraint("phase IN ('customer', 'inspection', 'before', 'after')", name="carpet_photos_phase_check"),
        CheckConstraint(
            "order_item_id IS NOT NULL OR (phase = 'customer' AND inspection_id IS NULL)",
            name="carpet_photos_preorder_context_check",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    carpet_id: Mapped[int] = mapped_column(ForeignKey("carpets.id", ondelete="RESTRICT"))
    order_item_id: Mapped[int | None] = mapped_column(BigInteger)
    media_file_id: Mapped[int] = mapped_column(ForeignKey("media_files.id", ondelete="RESTRICT"))
    inspection_id: Mapped[int | None] = mapped_column(BigInteger)
    phase: Mapped[str] = mapped_column(String(20))
    caption: Mapped[str | None] = mapped_column(Text)
    captured_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CarpetMediaConsent(Base):
    __tablename__ = "carpet_media_consents"
    __table_args__ = (
        ForeignKeyConstraint(
            ["carpet_id", "customer_id"], ["carpets.id", "carpets.customer_id"],
            ondelete="RESTRICT", name="carpet_media_consents_carpet_customer_fk",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    carpet_id: Mapped[int] = mapped_column(BigInteger)
    customer_id: Mapped[int] = mapped_column(BigInteger)
    consent_type: Mapped[str] = mapped_column(String(30))
    decision: Mapped[str] = mapped_column(String(20))
    consent_version: Mapped[str] = mapped_column(String(30))
    consent_text: Mapped[str] = mapped_column(Text)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.clock_timestamp())


class CarpetDamage(Base):
    __tablename__ = "carpet_damages"
    __table_args__ = (
        ForeignKeyConstraint(
            ["inspection_id", "order_item_id"],
            ["carpet_inspections.id", "carpet_inspections.order_item_id"],
            ondelete="RESTRICT", name="carpet_damages_inspection_fk",
        ),
        ForeignKeyConstraint(
            ["supersedes_id", "order_item_id"],
            ["carpet_damages.id", "carpet_damages.order_item_id"],
            ondelete="RESTRICT", name="carpet_damages_supersedes_fk",
        ),
        UniqueConstraint("id", "order_item_id", name="carpet_damages_id_item_unique"),
        UniqueConstraint("supersedes_id", name="carpet_damages_supersedes_unique"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_item_id: Mapped[int] = mapped_column(ForeignKey("order_items.id", ondelete="RESTRICT"))
    reported_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    source: Mapped[str] = mapped_column(String(20))
    inspection_id: Mapped[int | None] = mapped_column(BigInteger)
    supersedes_id: Mapped[int | None] = mapped_column(BigInteger)
    damage_type: Mapped[str] = mapped_column(String(30))
    severity: Mapped[str | None] = mapped_column(String(20))
    position_description: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CarpetObservationPhoto(Base):
    __tablename__ = "carpet_observation_photos"
    __table_args__ = (
        ForeignKeyConstraint(
            ["photo_id", "order_item_id"], ["carpet_photos.id", "carpet_photos.order_item_id"],
            ondelete="RESTRICT", name="carpet_observation_photos_photo_fk",
        ),
        ForeignKeyConstraint(
            ["stain_id", "order_item_id"], ["carpet_stains.id", "carpet_stains.order_item_id"],
            ondelete="RESTRICT", name="carpet_observation_photos_stain_fk",
        ),
        ForeignKeyConstraint(
            ["damage_id", "order_item_id"], ["carpet_damages.id", "carpet_damages.order_item_id"],
            ondelete="RESTRICT", name="carpet_observation_photos_damage_fk",
        ),
        CheckConstraint(
            "(stain_id IS NOT NULL AND damage_id IS NULL) OR "
            "(stain_id IS NULL AND damage_id IS NOT NULL)",
            name="carpet_observation_photos_target_check",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_item_id: Mapped[int] = mapped_column(BigInteger)
    photo_id: Mapped[int] = mapped_column(BigInteger)
    stain_id: Mapped[int | None] = mapped_column(BigInteger)
    damage_id: Mapped[int | None] = mapped_column(BigInteger)
    linked_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
