from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.models.order import Order
from app.models.user import User
from app.routes import admin_reports
from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked, facility  # noqa: F401
from test_payments_postgresql import apply, begin, bind, decide_quote, provider_result
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


PATH = "/api/admin/reports"


def freeze_report_clock(monkeypatch, value: datetime):
    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return value.astimezone(tz)

    monkeypatch.setattr(admin_reports, "datetime", FrozenDatetime)


def test_admin_reports_use_istanbul_period_and_capture_date(admin, facility, pg_client, pg_sessions, monkeypatch):
    admin_id, token = admin
    freeze_report_clock(monkeypatch, datetime(2026, 11, 2, 10, tzinfo=timezone.utc))
    start = datetime(2026, 11, 1, 21, tzinfo=timezone.utc)
    end = start + timedelta(days=7)
    decide_quote(pg_client, facility)
    failed = bind(pg_sessions, begin(pg_sessions, facility))
    apply(pg_sessions, provider_result(failed, status="failed"))
    payment = bind(pg_sessions, begin(pg_sessions, facility))
    verified = provider_result(payment, paid_at=start)
    apply(pg_sessions, verified)
    apply(pg_sessions, verified)

    with pg_sessions() as session:
        paid_order = session.get(Order, facility["order"])
        paid_order.created_at = start - timedelta(seconds=1)
        paid_order.status = "delivered"
        session.get(Order, facility["orders"][1]).created_at = datetime(2025, 12, 30, tzinfo=timezone.utc)
        for created_at, status in (
            (datetime(2026, 10, 30, tzinfo=timezone.utc), "pending"),
            (start, "pending"),
            (end - timedelta(seconds=1), "returned"),
            (end, "pending"),
        ):
            order = Order(customer_id=facility["customer"], vendor_id=facility["vendor"], created_at=created_at)
            session.add(order)
            if status != "pending":
                session.flush()
                order.status = status
        session.commit()

    assert pg_client.get(PATH).status_code == 401
    assert pg_client.get(PATH, headers=headers(facility["customer"], "customer")).status_code == 403
    assert pg_client.get(PATH, headers=token, params={"period": "daily"}).status_code == 422
    response = pg_client.get(PATH, headers=token, params={"period": "weekly"})
    assert response.headers["Cache-Control"] == "no-store"
    weekly = checked(response)
    assert (weekly["start_date"], weekly["end_date_exclusive"], weekly["timezone"]) == (
        "2026-11-02", "2026-11-09", "Europe/Istanbul",
    )
    assert weekly["order_count"] == 2 and weekly["delivered_order_count"] == 0
    assert Decimal(weekly["verified_gross_collected"]) == Decimal("447.30")
    assert [bucket["order_count"] for bucket in weekly["buckets"]] == [1, 0, 0, 0, 0, 0, 1]
    assert weekly["vendors"] == [{
        "vendor_id": facility["vendor"], "vendor_name": "SQL Test Firması", "order_count": 2,
        "delivered_order_count": 0,
    }]

    monthly = checked(pg_client.get(PATH, headers=token))
    assert monthly["period"] == "monthly"
    assert (monthly["start_date"], monthly["end_date_exclusive"]) == ("2026-11-01", "2026-12-01")
    assert monthly["order_count"] == 4 and monthly["delivered_order_count"] == 1
    assert [bucket["order_count"] for bucket in monthly["buckets"]] == [2, 2, 0, 0, 0]
    assert Decimal(monthly["verified_gross_collected"]) == Decimal("447.30")
    yearly = checked(pg_client.get(PATH, headers=token, params={"period": "yearly"}))
    assert yearly["order_count"] == 5 and yearly["delivered_order_count"] == 1
    assert len(yearly["buckets"]) == 12
    assert [bucket["order_count"] for bucket in yearly["buckets"][9:11]] == [1, 4]

    with pg_sessions() as session:
        session.get(User, admin_id).is_active = False
        session.commit()
    assert pg_client.get(PATH, headers=token).status_code == 403


def test_empty_month_has_real_leap_day_bucket(admin, pg_client, monkeypatch):
    _, token = admin
    freeze_report_clock(monkeypatch, datetime(2024, 2, 29, 12, tzinfo=timezone.utc))
    data = checked(pg_client.get(PATH, headers=token))
    assert data["order_count"] == data["delivered_order_count"] == 0
    assert data["vendors"] == [] and Decimal(data["verified_gross_collected"]) == 0
    assert data["buckets"][-1] == {
        "start_date": "2024-02-29", "end_date_exclusive": "2024-03-01", "order_count": 0,
    }
