from datetime import datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import text

from app.models.order import Order
from app.models.payment import Refund
from app.models.vendor import Vendor
from app.routes import vendor_finance
from app.services.report_calendar import REPORT_TIMEZONE
from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked, facility  # noqa: F401
from test_payments_postgresql import apply, begin, bind, decide_quote, provider_result
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


def test_vendor_report_scopes_orders_and_settled_finance_to_istanbul_dates(admin, facility, pg_client, pg_sessions, monkeypatch):
    with pg_sessions() as session:
        today = session.scalar(text("SELECT clock_timestamp()")).astimezone(REPORT_TIMEZONE).date()
    start_date = today - timedelta(days=today.weekday() + 14)
    end_date = start_date + timedelta(days=7)
    start = datetime.combine(start_date, time.min, REPORT_TIMEZONE)
    end = datetime.combine(end_date, time.min, REPORT_TIMEZONE)
    admin_id, _ = admin
    vendor_id = facility["vendor"]
    owner = headers(facility["owner"], "vendor_owner")
    customer = headers(facility["customer"], "customer")
    path = f"/api/vendors/{vendor_id}/finance/report"

    class FrozenDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return (start + timedelta(days=2)).astimezone(tz)

    monkeypatch.setattr(vendor_finance, "datetime", FrozenDatetime)
    with pg_sessions.begin() as session:
        session.get(Vendor, vendor_id).commission_rate = Decimal("10.00")
        foreign = Vendor(owner_user_id=facility["customer"], company_name="Diğer firma", phone_number="5550010000",
                         status="approved", reviewed_by=admin_id, reviewed_at=datetime.now(timezone.utc))
        session.add(foreign)
        session.flush()
        foreign_id = foreign.id
        session.add(Order(vendor_id=foreign_id, customer_id=facility["customer"], created_at=start))

    decide_quote(pg_client, facility)
    failed = bind(pg_sessions, begin(pg_sessions, facility))
    apply(pg_sessions, provider_result(failed, status="failed"))
    payment = bind(pg_sessions, begin(pg_sessions, facility))
    apply(pg_sessions, provider_result(payment, paid_at=start))

    with pg_sessions.begin() as session:
        paid_order = session.get(Order, facility["order"])
        paid_order.created_at = start - timedelta(seconds=1)
        paid_order.status = "delivered"
        session.get(Order, facility["orders"][1]).created_at = end
        session.add(Order(vendor_id=vendor_id, customer_id=facility["customer"], created_at=start + timedelta(days=1)))
        refund = Refund(payment_id=payment.id, requested_by=admin_id, amount=Decimal("25.10"), reason="Test iadesi")
        pending = Refund(payment_id=payment.id, requested_by=admin_id, amount=Decimal("3.00"), reason="Bekleyen kayıt")
        session.add_all([refund, pending])
        session.flush()
        refund.status = "succeeded"
        refund.provider_refund_id = "vendor-report-demo-refund"
        refund.refunded_at = refund.verified_at = end - timedelta(seconds=1)
        payout_id = session.scalar(text("""
            INSERT INTO vendor_payouts (vendor_id, provider, amount, requested_by)
            SELECT vendor_id, 'test_provider', vendor_net_amount, :admin_id
            FROM vendor_commissions WHERE payment_id = :payment_id RETURNING id
        """), {"payment_id": payment.id, "admin_id": admin_id})
        session.execute(text("""
            INSERT INTO vendor_payout_items (payout_id, commission_id, amount)
            SELECT :payout_id, id, vendor_net_amount FROM vendor_commissions WHERE payment_id = :payment_id
        """), {"payout_id": payout_id, "payment_id": payment.id})
        session.execute(text("UPDATE vendor_payouts SET status = 'processing' WHERE id = :id"), {"id": payout_id})
        paid_at = session.scalar(text("""
            UPDATE vendor_payouts SET status = 'succeeded', provider_payout_id = 'vendor-report-demo-payout'
            WHERE id = :id RETURNING paid_at
        """), {"id": payout_id})
        paid_day = paid_at.astimezone(REPORT_TIMEZONE).date().isoformat()

    assert pg_client.get(path).status_code == 401
    assert pg_client.get(path, headers=customer).status_code == 403
    assert pg_client.get(path, headers=headers(facility["courier"], "courier")).status_code == 403
    assert pg_client.get(path, headers=headers(facility["customer"], "vendor_owner")).status_code == 403
    response = pg_client.get(path, headers=owner, params={"period": "weekly"})
    report = checked(response)
    assert response.headers["Cache-Control"] == "private, no-store"
    assert (report["start_date"], report["end_date_exclusive"], report["order_count"], report["delivered_order_count"]) == (
        start_date.isoformat(), end_date.isoformat(), 1, 0,
    )
    assert report["verified_gross_collected"] == "447.30"
    assert report["commission_amount"] == "44.73"
    assert report["refunded_amount"] == "25.10"
    assert Decimal(report["paid_out_amount"]) == 0
    assert [bucket["order_count"] for bucket in report["buckets"]] == [0, 1, 0, 0, 0, 0, 0]
    assert report["buckets"][0]["verified_gross_collected"] == "447.30"

    delivered_only = checked(pg_client.get(path, headers=owner, params={"period": "weekly", "status": "delivered"}))
    assert delivered_only["order_count"] == 0
    assert delivered_only["verified_gross_collected"] == report["verified_gross_collected"]

    foreign_path = f"/api/vendors/{foreign_id}/finance/report"
    other = checked(pg_client.get(foreign_path, headers=headers(facility["customer"], "vendor_owner"), params={"period": "weekly"}))
    assert other["order_count"] == 1
    for field in ("verified_gross_collected", "commission_amount", "refunded_amount", "paid_out_amount"):
        assert Decimal(other[field]) == 0

    params = {"period": "custom", "start_date": end_date.isoformat(), "end_date": end_date.isoformat()}
    day = checked(pg_client.get(path, headers=owner, params=params))
    assert day["end_date_exclusive"] == (end_date + timedelta(days=1)).isoformat() and day["order_count"] == 1
    assert Decimal(day["verified_gross_collected"]) == 0
    payout_day = checked(pg_client.get(path, headers=owner, params=params | {"start_date": paid_day, "end_date": paid_day}))
    assert payout_day["paid_out_amount"] == "402.57"
    assert pg_client.get(path, headers=owner, params=params | {"start_date": paid_day}).status_code == 422
    too_early = (end_date - timedelta(days=366)).isoformat()
    assert pg_client.get(path, headers=owner, params=params | {"start_date": too_early}).status_code == 422
    assert pg_client.get(path, headers=owner, params={"period": "custom"}).status_code == 422
