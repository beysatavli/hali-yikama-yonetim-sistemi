from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class InspectionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    carpet_type_id: int = Field(gt=0)
    length_m: Decimal = Field(gt=0, max_digits=8, decimal_places=3)
    width_m: Decimal = Field(gt=0, max_digits=8, decimal_places=3)
    has_stains: bool
    condition_description: str | None = None
    inspection_note: str | None = None

    @model_validator(mode="after")
    def dimensions_are_finite(self):
        if not self.length_m.is_finite() or not self.width_m.is_finite():
            raise ValueError("Ölçüler geçerli sayısal değerler olmalıdır.")
        return self
