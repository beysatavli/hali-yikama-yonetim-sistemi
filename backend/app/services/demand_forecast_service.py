from collections import defaultdict
from datetime import date, datetime, time, timedelta
from statistics import mean

from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from app.models.location import District
from app.models.order import Order
from app.models.order_address import OrderAddress
from app.repositories.search import TURKISH_LOWER, TURKISH_UPPER
from app.schemas.demand_forecast import DemandDay, DemandForecast, DemandForecastMode
from app.services.order_estimate_service import location_key
from app.services.report_calendar import REPORT_TIMEZONE


def address_name_key(column):
    return func.lower(func.translate(func.normalize(func.trim(column)), TURKISH_UPPER, TURKISH_LOWER))


def history_group(day: date, mode: DemandForecastMode) -> tuple[int | None, int]:
    # Winter Dec–Feb, spring Mar–May, summer Jun–Aug, autumn Sep–Nov.
    season = day.month % 12 // 3 if mode == "seasonal" else None
    return season, day.weekday()


def forecast_demand(
    db: Session, today: date, days: int, vendor_id: int | None, *,
    district: District | None = None, mode: DemandForecastMode = "recent",
) -> DemandForecast:
    lower = today - timedelta(weeks=104 if mode == "seasonal" else 8)
    local_day = cast(func.timezone(REPORT_TIMEZONE.key, Order.created_at), Date)
    statement = select(local_day, func.count()).where(
        Order.created_at >= datetime.combine(lower, time.min, REPORT_TIMEZONE),
        Order.created_at < datetime.combine(today, time.min, REPORT_TIMEZONE),
    ).group_by(local_day)
    if vendor_id is not None:
        statement = statement.where(Order.vendor_id == vendor_id)
    if district is not None:
        statement = statement.join(OrderAddress, OrderAddress.order_id == Order.id).where(
            OrderAddress.address_type == "pickup",
            address_name_key(OrderAddress.city_name) == location_key(district.city.name),
            address_name_key(OrderAddress.district_name) == location_key(district.name),
        )
    totals = dict(db.execute(statement).all())
    history_start = min(totals, default=None)
    history_counts = defaultdict(list)
    day = history_start
    while day is not None and day < today:
        history_counts[history_group(day, mode)].append(totals.get(day, 0))
        day += timedelta(days=1)

    predictions = []
    for offset in range(1, days + 1):
        prediction_date = today + timedelta(days=offset)
        history = history_counts[history_group(prediction_date, mode)]
        predictions.append(DemandDay(
            date=prediction_date, historical_days=len(history),
            expected_order_count=round(mean(history), 2) if history else None,
        ))
    return DemandForecast(
        vendor_id=vendor_id, district_id=district.id if district is not None else None, mode=mode,
        history_start=history_start, history_end_exclusive=today, items=predictions,
    )
