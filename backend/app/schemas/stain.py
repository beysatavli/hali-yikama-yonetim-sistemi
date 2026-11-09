from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StainCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stain_type_id: int = Field(gt=0)
    custom_type_name: str | None = Field(default=None, max_length=150)
    quantity: int = Field(default=1, ge=1)
    severity: Literal["light", "medium", "heavy", "unknown"] | None = None
    position_description: str | None = None
    age_description: str | None = None
    previous_treatment: str | None = None
    description: str | None = None
    supersedes_id: int | None = Field(default=None, gt=0)
