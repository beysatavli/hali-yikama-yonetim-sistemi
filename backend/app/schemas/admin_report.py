from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel


ReportPeriod = Literal["weekly", "monthly", "yearly"]


class AdminReportBucket(BaseModel):
    start_date: date
    end_date_exclusive: date
    order_count: int


class AdminReportVendor(BaseModel):
    vendor_id: int
    vendor_name: str
    order_count: int
    delivered_order_count: int


class AdminReport(BaseModel):
    period: ReportPeriod
    start_date: date
    end_date_exclusive: date
    timezone: Literal["Europe/Istanbul"] = "Europe/Istanbul"
    order_count: int
    delivered_order_count: int
    verified_gross_collected: Decimal
    currency: Literal["TRY"] = "TRY"
    buckets: list[AdminReportBucket]
    vendors: list[AdminReportVendor]
