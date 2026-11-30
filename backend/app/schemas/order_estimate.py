from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.order import OrderAddressCreate, OrderItemCreate
from app.schemas.stain import StainCreate


class EstimateStain(StainCreate):
    quantity: int = Field(default=1, ge=1, le=10000)
    supersedes_id: None = None


class RequestedExtraService(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    extra_service_id: int = Field(gt=0)
    customer_note: str | None = Field(default=None, min_length=1, max_length=2000)


class EstimateItem(OrderItemCreate):
    extra_services: list[RequestedExtraService] = Field(default_factory=list, max_length=20)
    stains: list[EstimateStain] = Field(default_factory=list, max_length=20)
    stain_treatment_requested: bool = Field(default=False, strict=True)

    @model_validator(mode="after")
    def validate_requests(self):
        ids = [service.extra_service_id for service in self.extra_services]
        if len(set(ids)) != len(ids):
            raise ValueError("Aynı ek hizmet halı için bir kez seçilebilir.")
        if self.stains and self.declared_has_stains is False:
            raise ValueError("Leke kaydı varken declared_has_stains false olamaz.")
        if self.stain_treatment_requested and not self.stains:
            raise ValueError("Leke çıkarma ön fiyatı için en az bir lekenin türünü ve adedini bildirin.")
        return self


class OrderEstimatePreview(BaseModel):
    model_config = ConfigDict(extra="forbid")

    vendor_id: int = Field(gt=0)
    pickup_district_id: int = Field(gt=0)
    delivery_district_id: int = Field(gt=0)
    customer_note: str | None = None
    pickup_address: OrderAddressCreate
    delivery_address: OrderAddressCreate
    items: list[EstimateItem] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def distinct_carpets(self):
        ids = [item.carpet_id for item in self.items]
        if len(set(ids)) != len(ids):
            raise ValueError("Aynı halı siparişte bir kez seçilebilir.")
        return self


class OrderWithEstimate(OrderEstimatePreview):
    # Match the complete priced preview, including line distribution and optional
    # return fee, rather than trusting a client-supplied amount or only the total.
    preview_token: Annotated[str, Field(min_length=64, max_length=64, pattern=r"^[0-9a-f]{64}$")]
    terms_version: str | None = Field(default=None, min_length=1, max_length=30)


class ReorderItem(BaseModel):
    carpet_id: int
    name: str
    extra_service_ids: list[int]
    unavailable_extra_service_ids: list[int]


class ReorderDraft(BaseModel):
    source_order_id: int
    vendor_id: int
    items: list[ReorderItem]
    archived_carpet_ids: list[int]
