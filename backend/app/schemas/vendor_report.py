from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from app.enums.order_status import OrderStatus
from app.schemas.admin_report import AdminReportBucket


VendorReportPeriod = Literal["weekly", "monthly", "yearly", "custom"]


class VendorReportQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")

    period: VendorReportPeriod = "monthly"
    start_date: date | None = None
    end_date: date | None = None
    status: OrderStatus | None = None

    @model_validator(mode="after")
    def check_dates(self):
        if self.period != "custom":
            if self.start_date is not None or self.end_date is not None:
                raise ValueError("Özel tarih aralığını seçip başlangıç ve bitiş tarihlerini girin.")
        elif (
            self.start_date is None or self.end_date is None or self.end_date == date.max
            or not 0 <= (self.end_date - self.start_date).days <= 365
        ):
            raise ValueError("Başlangıç ve bitiş tarihleri ile en fazla 366 günlük geçerli bir aralık girin.")
        return self


class VendorReportBucket(AdminReportBucket):
    delivered_order_count: int
    verified_gross_collected: Decimal


class VendorReport(BaseModel):
    period: VendorReportPeriod
    start_date: date
    end_date_exclusive: date
    timezone: Literal["Europe/Istanbul"] = "Europe/Istanbul"
    currency: Literal["TRY"] = "TRY"
    order_count: int
    delivered_order_count: int
    verified_gross_collected: Decimal
    commission_amount: Decimal
    refunded_amount: Decimal
    paid_out_amount: Decimal
    buckets: list[VendorReportBucket]
