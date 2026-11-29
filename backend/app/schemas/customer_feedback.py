from datetime import datetime
from typing import Annotated, Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, computed_field, field_validator, model_validator


Category = Literal["cleaning_quality", "carpet_damage", "missing_item", "late_delivery", "pricing", "staff_behavior", "other"]
ComplaintStatus = Literal["open", "under_review", "resolved", "rejected"]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000, pattern=r"^[^\x00]*$")]


ReviewCriterion = Literal["cleaning_quality", "stain_removal", "staff", "on_time_delivery", "price_performance"]
ReviewScore = Annotated[int, Field(ge=1, le=5, strict=True)]


class ReviewCriterionRating(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    criterion: ReviewCriterion
    rating: ReviewScore


class ReviewCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rating: ReviewScore
    review_text: Note | None = None
    criterion_ratings: list[ReviewCriterionRating] = Field(default_factory=list, max_length=5)

    @field_validator("criterion_ratings")
    @classmethod
    def unique_criteria(cls, values: list[ReviewCriterionRating]) -> list[ReviewCriterionRating]:
        if len({value.criterion for value in values}) != len(values):
            raise ValueError("Her ölçüt için tek puan girilebilir.")
        return values


class ReviewPhotoRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int

    @computed_field
    @property
    def content_url(self) -> str:
        return f"/api/review-photos/{self.id}/content"


class PublicReviewRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vendor_id: int
    rating: int
    review_text: str | None
    created_at: datetime
    criterion_ratings: list[ReviewCriterionRating]
    photos: list[ReviewPhotoRead]


class ReviewRead(PublicReviewRead):
    order_id: int


class ReviewReplyWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    body: Note


class ReviewReplyRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    review_id: int
    body: str
    created_at: datetime
    updated_at: datetime


class VendorReviewRead(PublicReviewRead):
    reply: ReviewReplyRead | None


class ReviewModerationWrite(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hidden: bool = Field(strict=True)
    reason: Note


class ReviewModerationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    review_id: int
    hidden: bool
    reason: str
    moderated_by: int
    moderated_at: datetime


class AdminReviewRead(ReviewRead):
    reply: ReviewReplyRead | None
    moderation: ReviewModerationRead | None


ReviewReportStatus = Literal["pending", "resolved", "dismissed"]


class ReviewReportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: Note


class ReviewReportReceipt(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    review_id: int
    status: ReviewReportStatus
    created_at: datetime


class ReviewReportRead(ReviewReportReceipt):
    reporter_user_id: int
    reason: str
    resolution: str | None
    resolved_by: int | None
    resolved_at: datetime | None


class ReviewReportUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["resolved", "dismissed"]
    resolution: Note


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
