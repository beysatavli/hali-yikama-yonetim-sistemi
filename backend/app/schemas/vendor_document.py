from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator, model_validator


DocumentType = Literal[
    "tax_certificate", "trade_registry", "activity_certificate",
    "business_license", "signature_circular", "other",
]
ReviewDecision = Literal["approved", "rejected"]
DocumentStatus = Literal["pending", "approved", "rejected"]


class DocumentSubmission(BaseModel):
    document_type: DocumentType
    valid_from: date | None = None
    valid_until: date | None = None

    @model_validator(mode="after")
    def validate_dates(self):
        if self.valid_from is not None and self.valid_until is not None and self.valid_until < self.valid_from:
            raise ValueError("Bitiş tarihi başlangıç tarihinden önce olamaz.")
        return self


class DocumentReview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ReviewDecision
    review_note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] | None = None

    @field_validator("review_note")
    @classmethod
    def validate_note(cls, value):
        if value and "\x00" in value:
            raise ValueError("İnceleme notu geçersiz karakter içeriyor.")
        return value or None

    @model_validator(mode="after")
    def require_rejection_note(self):
        if self.status == "rejected" and self.review_note is None:
            raise ValueError("Reddedilen evrak için inceleme notu gerekiyor.")
        return self


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    vendor_id: int
    submitted_by: int
    document_type: DocumentType
    version_number: int
    original_file_name: str
    mime_type: str
    file_size_bytes: int
    valid_from: date | None
    valid_until: date | None
    status: DocumentStatus
    submitted_at: datetime
    reviewed_by: int | None
    reviewed_at: datetime | None
    review_note: str | None


class DocumentPage(BaseModel):
    items: list[DocumentRead]
    has_more: bool
