from datetime import date
from typing import Literal

from pydantic import BaseModel


DemandForecastMode = Literal["recent", "seasonal"]


class DemandDay(BaseModel):
    date: date
    expected_order_count: float | None
    historical_days: int


class DemandForecast(BaseModel):
    vendor_id: int | None
    district_id: int | None
    mode: DemandForecastMode
    history_start: date | None
    history_end_exclusive: date
    items: list[DemandDay]
