from datetime import datetime
from decimal import Decimal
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
    severity: Literal["light", "moderate", "heavy"] | None = None


class CarpetSuggestion(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: FindingLabel
    confidence: Ratio | None = None


class CarpetTypeSuggestion(CarpetSuggestion):
    code: Literal["wool", "shaggy", "handwoven", "machine_woven", "silk", "kilim", "other"] | None = None


class FindingResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    image_usable: bool = Field(strict=True)
    findings: list[CarpetFinding] = Field(max_length=30)
    carpet_type: CarpetTypeSuggestion | None = None
    texture: CarpetSuggestion | None = None

    @model_validator(mode="after")
    def require_usable_photo(self):
        if not self.image_usable and (self.findings or self.carpet_type or self.texture):
            raise ValueError("İncelenemeyen fotoğrafta bulgu gönderilemez.")
        return self


class PhotoPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x: Ratio
    y: Ratio


Corners = Annotated[list[PhotoPoint], Field(min_length=4, max_length=4)]
CardDimension = Annotated[Decimal, Field(gt=0, max_digits=8, decimal_places=3)]
Texture = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120, pattern=r"^[^\x00]+$")]


class ReferenceMeasurement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reference_corners: Corners
    carpet_corners: Corners
    reference_width_m: Annotated[float, Field(ge=0.03, le=2, allow_inf_nan=False)]
    reference_length_m: Annotated[float, Field(ge=0.03, le=2, allow_inf_nan=False)]


class MeasurementRead(BaseModel):
    width_m: Decimal
    length_m: Decimal
    sqm: Decimal


class CarpetAnalysisCorrection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    carpet_type_id: int | None = Field(default=None, gt=0, le=2**63 - 1, strict=True)
    texture: Texture | None = None
    has_stains: bool | None = Field(default=None, strict=True)
    width_m: CardDimension | None = None
    length_m: CardDimension | None = None

    @model_validator(mode="after")
    def paired_measurements(self):
        if not self.model_fields_set:
            raise ValueError("Halı kartı için en az bir alan girin.")
        if ("width_m" in self.model_fields_set) != ("length_m" in self.model_fields_set) or (
            (self.width_m is None) != (self.length_m is None)
        ):
            raise ValueError("En ve boy birlikte girilmelidir.")
        return self


class CarpetAnalysisRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    photo_id: int
    order_item_id: int | None
    carpet_id: int
    model_name: str
    model_version: str
    status: Literal["succeeded", "failed"]
    raw_result: dict
    error_message: str | None
    analysed_at: datetime


class CarpetAnalysisPage(BaseModel):
    items: list[CarpetAnalysisRead]
    has_more: bool
