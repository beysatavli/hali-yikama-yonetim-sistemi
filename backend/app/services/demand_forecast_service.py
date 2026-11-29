from datetime import date, datetime, time, timedelta
from statistics import mean

from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from app.models.order import Order
from app.schemas.demand_forecast import DemandDay, DemandForecast
from app.services.admin_report_service import REPORT_TIMEZONE


def forecast_demand(db: Session, today: date, days: int, vendor_id: int | None) -> DemandForecast:
    lower = today - timedelta(weeks=8)
    local_day = cast(func.timezone(REPORT_TIMEZONE.key, Order.created_at), Date)
    statement = select(local_day, func.count()).where(
        Order.created_at >= datetime.combine(lower, time.min, REPORT_TIMEZONE),
        Order.created_at < datetime.combine(today, time.min, REPORT_TIMEZONE),
    ).group_by(local_day)
    if vendor_id is not None:
        statement = statement.where(Order.vendor_id == vendor_id)
    totals = dict(db.execute(statement).all())
    history_start = min(totals, default=None)
    weekdays = [[] for _ in range(7)]
    day = history_start
    while day is not None and day < today:
        weekdays[day.weekday()].append(totals.get(day, 0))
        day += timedelta(days=1)

    predictions = []
    for offset in range(1, days + 1):
        prediction_date = today + timedelta(days=offset)
        history = weekdays[prediction_date.weekday()]
        predictions.append(DemandDay(
            date=prediction_date, historical_days=len(history),
            expected_order_count=round(mean(history), 2) if history else None,
        ))
    return DemandForecast(
        vendor_id=vendor_id, history_start=history_start, history_end_exclusive=today, items=predictions,
    )
