from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator


Ratio = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False, strict=True)]
FindingLabel = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120, pattern=r"^[^\x00]+$")]


class FindingRegion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    left: Ratio
    top: Ratio
    right: Ratio
    bottom: Ratio

    @model_validator(mode="after")
    def valid_area(self):
        if self.left >= self.right or self.top >= self.bottom:
            raise ValueError("Bulguların bölgesi pozitif alan içermelidir.")
        return self


class CarpetFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["stain", "damage"]
    label: FindingLabel
    confidence: Ratio
    region: FindingRegion | None = None


class FindingResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    image_usable: bool = Field(strict=True)
    findings: list[CarpetFinding] = Field(max_length=30)

    @model_validator(mode="after")
    def require_usable_photo(self):
        if not self.image_usable and self.findings:
            raise ValueError("İncelenemeyen fotoğrafta bulgu gönderilemez.")
        return self


class CarpetAnalysisRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    photo_id: int
    order_item_id: int
    model_name: str
    model_version: str
    status: Literal["succeeded", "failed"]
    raw_result: dict
    error_message: str | None
    analysed_at: datetime


class CarpetAnalysisPage(BaseModel):
    items: list[CarpetAnalysisRead]
    has_more: bool
