from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.schemas.stain import StainCreate


PhotoPhase = Literal["customer", "inspection", "before", "after"]


class PhotoCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    phase: PhotoPhase
    inspection_id: int | None = Field(default=None, gt=0)
    caption: str | None = Field(default=None, max_length=2000)
    captured_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def inspection_context_matches(self):
        if self.phase == "inspection" and self.inspection_id is None:
            raise ValueError("Kontrol fotoğrafı fiziksel kontrol sürümüne bağlanmalıdır.")
        if self.phase == "customer" and self.inspection_id is not None:
            raise ValueError("Müşteri fotoğrafına fiziksel kontrol eklenemez.")
        return self


class EvidenceStainCreate(StainCreate):
    inspection_id: int | None = Field(default=None, gt=0)


class DamageCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    inspection_id: int | None = Field(default=None, gt=0)
    supersedes_id: int | None = Field(default=None, gt=0)
    damage_type: Literal["tear", "unravelling", "burn", "color_fading", "fringe_problem", "deformation", "other"]
    severity: Literal["light", "medium", "heavy", "unknown"] | None = None
    position_description: str | None = Field(default=None, max_length=2000)
    description: str = Field(min_length=1, max_length=4000)


class ObservationPhotoCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stain_id: int | None = Field(default=None, gt=0)
    damage_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def exactly_one_observation(self):
        if (self.stain_id is None) == (self.damage_id is None):
            raise ValueError("Fotoğraf bir lekeye veya bir hasara bağlanmalıdır.")
        return self
