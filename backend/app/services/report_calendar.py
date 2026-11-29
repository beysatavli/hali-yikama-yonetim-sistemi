from datetime import date, timedelta
from zoneinfo import ZoneInfo

from app.schemas.admin_report import ReportPeriod


REPORT_TIMEZONE = ZoneInfo("Europe/Istanbul")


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
