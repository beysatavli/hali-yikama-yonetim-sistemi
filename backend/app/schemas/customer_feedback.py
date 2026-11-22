from datetime import datetime
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


Category = Literal["cleaning_quality", "carpet_damage", "missing_item", "late_delivery", "pricing", "staff_behavior", "other"]
ComplaintStatus = Literal["open", "under_review", "resolved", "rejected"]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000, pattern=r"^[^\x00]*$")]


class ReviewCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rating: int = Field(ge=1, le=5, strict=True)
    review_text: Note | None = None


class PublicReviewRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vendor_id: int
    rating: int
    review_text: str | None
    created_at: datetime


class ReviewRead(PublicReviewRead):
    order_id: int


class ComplaintCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: Category
    description: Note


class ComplaintUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["under_review", "resolved", "rejected"]
    resolution: Note | None = None

    @model_validator(mode="after")
    def validate_resolution(self):
        if (self.status in {"resolved", "rejected"}) != (self.resolution is not None):
            raise ValueError("Sonuçlandırılan şikâyet için açıklama belirtilmelidir.")
        return self


class ComplaintRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int
    vendor_id: int
    category: Category
    description: str
    status: ComplaintStatus
    resolution: str | None
    resolved_at: datetime | None
    created_at: datetime
    updated_at: datetime


class NotificationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: int | None
    notification_type: str
    title: str
    message: str
    is_read: bool
    read_at: datetime | None
    created_at: datetime


Item = TypeVar("Item")


class FeedbackPage(BaseModel, Generic[Item]):
    items: list[Item]
    has_more: bool
