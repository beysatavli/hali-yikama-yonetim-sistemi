from decimal import Decimal
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field

Money = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2, allow_inf_nan=False)]
PricingKind = Literal['stains', 'extras', 'areas']
PricingUnit = Literal['per_stain', 'per_sqm', 'per_carpet', 'fixed']


class PriceCreate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    catalog_id: int = Field(gt=0)
    unit_price: Money = Decimal('0')
    pricing_unit: PricingUnit = 'fixed'
    pickup_fee: Money = Decimal('0')
    delivery_fee: Money = Decimal('0')
    return_fee: Money = Decimal('0')


class PriceUpdate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    unit_price: Money | None = None
    pricing_unit: PricingUnit | None = None
    pickup_fee: Money | None = None
    delivery_fee: Money | None = None
    return_fee: Money | None = None
    is_active: bool | None = Field(default=None, strict=True)


class MinimumOrderUpdate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    minimum_order_amount: Money
