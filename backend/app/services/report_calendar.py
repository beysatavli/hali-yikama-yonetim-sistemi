from calendar import monthrange
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.schemas.admin_report import ReportPeriod


REPORT_TIMEZONE = ZoneInfo("Europe/Istanbul")


def add_calendar_months(start: datetime, months: int) -> datetime:
    year_delta, month_index = divmod(start.month - 1 + months, 12)
    year, month = start.year + year_delta, month_index + 1
    return start.replace(year=year, month=month, day=min(start.day, monthrange(year, month)[1]))


def _next_month(day: date) -> date:
    return (day.replace(day=28) + timedelta(days=4)).replace(day=1)


def bucket_edges(today: date, period: ReportPeriod) -> list[date]:
    if period == "yearly":
        return [date(today.year, month, 1) for month in range(1, 13)] + [date(today.year + 1, 1, 1)]
    if period == "weekly":
        monday = today - timedelta(days=today.weekday())
        return [monday + timedelta(days=day) for day in range(8)]

    start = today.replace(day=1)
    end = _next_month(start)
    return [start + timedelta(days=day) for day in range(0, (end - start).days, 7)] + [end]
