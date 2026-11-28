from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StrictBool, StringConstraints, model_validator


QualityNote = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000, pattern=r"^[^\x00]*$")]

QualityResult = Literal["passed", "rework_required", "failed"]


class QualityResults(BaseModel):
    overall_result: QualityResult
    stain_result: Literal["not_applicable", "removed", "reduced", "unchanged"] = "not_applicable"
    odor_result: Literal["acceptable", "unacceptable"]
    moisture_result: Literal["dry", "damp"]
    physical_condition_result: Literal["unchanged", "new_damage", "needs_review"]
    fringe_result: Literal["not_applicable", "acceptable", "needs_repair"] = "not_applicable"
    extra_services_verified: StrictBool = False


class QualityCheckCreate(QualityResults):
    model_config = ConfigDict(extra="forbid")

    notes: QualityNote | None = None
    rework_reason: QualityNote | None = None

    @model_validator(mode="after")
    def require_rework_reason(self):
        if self.overall_result == "rework_required" and self.rework_reason is None:
            raise ValueError("Yeniden işlem için gerekçe gereklidir.")
        return self


class QualityCheckRead(QualityResults):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_item_id: int
    checked_by: int
    notes: str | None
    rework_reason: str | None
    checked_at: datetime


class QualityCheckPage(BaseModel):
    items: list[QualityCheckRead]
    offset: int
    limit: int
    has_more: bool
