from datetime import datetime

from sqlalchemy import (
    BigInteger, DateTime, ForeignKey, ForeignKeyConstraint, SmallInteger, String, Text, UniqueConstraint, select, text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class VendorReview(Base):
    __tablename__ = "vendor_reviews"
    __table_args__ = (
        ForeignKeyConstraint(["order_id", "customer_id"], ["orders.id", "orders.customer_id"]),
        ForeignKeyConstraint(["order_id", "vendor_id"], ["orders.id", "orders.vendor_id"]),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_id: Mapped[int] = mapped_column(BigInteger, unique=True)
    customer_id: Mapped[int] = mapped_column(BigInteger)
    vendor_id: Mapped[int] = mapped_column(BigInteger)
    rating: Mapped[int] = mapped_column(SmallInteger)
    review_text: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("clock_timestamp()"))
    criterion_ratings: Mapped[list["VendorReviewRating"]] = relationship(
        order_by="VendorReviewRating.criterion", lazy="raise",
    )
    photos: Mapped[list["VendorReviewPhoto"]] = relationship(order_by="VendorReviewPhoto.id", lazy="raise")
    reply: Mapped["VendorReviewReply | None"] = relationship(lazy="raise")
    moderation: Mapped["VendorReviewModeration | None"] = relationship(lazy="raise")


class VendorReviewRating(Base):
    __tablename__ = "vendor_review_ratings"
    __table_args__ = (UniqueConstraint("review_id", "criterion"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    review_id: Mapped[int] = mapped_column(ForeignKey("vendor_reviews.id", ondelete="RESTRICT"))
    criterion: Mapped[str] = mapped_column(String(40))
    rating: Mapped[int] = mapped_column(SmallInteger)


class VendorReviewPhoto(Base):
    __tablename__ = "vendor_review_photos"
    __table_args__ = (UniqueConstraint("review_id", "media_file_id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    review_id: Mapped[int] = mapped_column(ForeignKey("vendor_reviews.id", ondelete="RESTRICT"))
    media_file_id: Mapped[int] = mapped_column(ForeignKey("media_files.id", ondelete="RESTRICT"))
    uploaded_by: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))


class VendorReviewReply(Base):
    __tablename__ = "vendor_review_replies"

    review_id: Mapped[int] = mapped_column(ForeignKey("vendor_reviews.id"), primary_key=True)
    author_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("clock_timestamp()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("clock_timestamp()"))


class VendorReviewModeration(Base):
    __tablename__ = "vendor_review_moderation"

    review_id: Mapped[int] = mapped_column(ForeignKey("vendor_reviews.id"), primary_key=True)
    hidden: Mapped[bool]
    reason: Mapped[str] = mapped_column(Text)
    moderated_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    moderated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class VendorReviewReport(Base):
    __tablename__ = "vendor_review_reports"
    __table_args__ = (UniqueConstraint("review_id", "reporter_user_id"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    review_id: Mapped[int] = mapped_column(ForeignKey("vendor_reviews.id"))
    reporter_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), server_default=text("'pending'"))
    resolution: Mapped[str | None] = mapped_column(Text)
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("clock_timestamp()"))


def review_is_visible():
    return ~select(VendorReviewModeration.review_id).where(
        VendorReviewModeration.review_id == VendorReview.id, VendorReviewModeration.hidden.is_(True),
    ).correlate(VendorReview).exists()


class CustomerComplaint(Base):
    __tablename__ = "customer_complaints"
    __table_args__ = (
        ForeignKeyConstraint(["order_id", "customer_id"], ["orders.id", "orders.customer_id"]),
        ForeignKeyConstraint(["order_id", "vendor_id"], ["orders.id", "orders.vendor_id"]),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    order_id: Mapped[int] = mapped_column(BigInteger)
    customer_id: Mapped[int] = mapped_column(BigInteger)
    vendor_id: Mapped[int] = mapped_column(BigInteger)
    category: Mapped[str] = mapped_column(String(30))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), server_default=text("'open'"))
    resolution: Mapped[str | None] = mapped_column(Text)
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("clock_timestamp()"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("clock_timestamp()"))


class UserNotification(Base):
    __tablename__ = "user_notifications"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"))
    notification_type: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(160))
    message: Mapped[str] = mapped_column(Text)
    is_read: Mapped[bool] = mapped_column(server_default=text("false"))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=text("clock_timestamp()"))
