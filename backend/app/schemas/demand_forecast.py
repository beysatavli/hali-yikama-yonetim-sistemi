from datetime import date

from pydantic import BaseModel


class DemandDay(BaseModel):
    date: date
    expected_order_count: float | None
    historical_days: int


class DemandForecast(BaseModel):
    vendor_id: int | None
    history_start: date | None
    history_end_exclusive: date
    items: list[DemandDay]
