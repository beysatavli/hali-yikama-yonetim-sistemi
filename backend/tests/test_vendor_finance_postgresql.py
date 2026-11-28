from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import text

from app.models.payment import Refund
from app.models.user import User
from app.models.vendor import Vendor
from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked, facility  # noqa: F401
from test_order_operations_postgresql import add_staff
from test_payments_postgresql import apply, begin, bind, decide_quote, provider_result
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


def test_vendor_finance_lists_only_own_records_and_summaries(admin, facility, pg_client, pg_sessions):
    admin_id, _ = admin
    vendor_id = facility["vendor"]
    owner = headers(facility["owner"], "vendor_owner")
    customer = headers(facility["customer"], "customer")
    courier = headers(facility["courier"], "courier")
    prefix = f"/api/vendors/{vendor_id}/finance"

    with pg_sessions.begin() as session:
        session.get(Vendor, vendor_id).commission_rate = Decimal("10")
        manager_id = add_staff(session, facility, "vendor_manager")
        outsider = User(full_name="İkinci firma sahibi", phone_number=uuid4().hex[:20], password_hash="unused")
        session.add(outsider)
        session.flush()
        another_vendor = Vendor(owner_user_id=outsider.id, company_name="İkinci Demo Firma", phone_number="5550010000",
                                status="approved", reviewed_by=admin_id, reviewed_at=datetime.now(timezone.utc))
        session.add(another_vendor)
        session.flush()
        other_prefix = f"/api/vendors/{another_vendor.id}/finance"
        other_owner = headers(outsider.id, "vendor_owner")

    decide_quote(pg_client, facility)
    payment = bind(pg_sessions, begin(pg_sessions, facility))
    apply(pg_sessions, provider_result(payment))
    with pg_sessions.begin() as session:
        refund = Refund(payment_id=payment.id, requested_by=admin_id, amount=Decimal("25.00"), reason="Kurgusal iade")
        session.add(refund)
        session.flush()
        refund_id = refund.id
        payout_id = session.scalar(text("""
            INSERT INTO vendor_payouts (vendor_id, provider, amount, requested_by)
            VALUES (:vendor_id, 'test_provider', 100.00, :admin_id) RETURNING id
        """), {"vendor_id": vendor_id, "admin_id": admin_id})

    manager = headers(manager_id, "vendor_manager")
    endpoint_ids = {"payments": payment.id, "refunds": refund_id, "payouts": payout_id}
    for endpoint in ("payments", "refunds", "commissions", "payouts"):
        path = f"{prefix}/{endpoint}"
        assert pg_client.get(path).status_code == 401
        for token in (customer, courier, other_owner):
            assert pg_client.get(path, headers=token).status_code == 403
        assert pg_client.post(path, headers=owner, json={}).status_code == 405
        response = pg_client.get(path, headers=manager)
        page = checked(response)
        assert response.headers["Cache-Control"] == "private, no-store"
        assert len(page["items"]) == 1
        item = page["items"][0]
        if endpoint == "commissions":
            assert item["payment_id"] == payment.id and item["commission_amount"] == "44.73"
        else:
            assert item["id"] == endpoint_ids[endpoint]
        own_empty = checked(pg_client.get(path, headers=owner, params={"offset": 1, "limit": 1}))
        assert not own_empty["items"]
        other_page = checked(pg_client.get(f"{other_prefix}/{endpoint}", headers=other_owner,
                                           params={"vendor_id": vendor_id}))
        assert not other_page["items"]
        if endpoint == "payments":
            assert item["status"] == "verified"
            assert own_empty["summary"] == page["summary"]
            assert page["summary"]["gross_collected"] == "447.30"
            assert Decimal(other_page["summary"]["gross_collected"]) == 0
            assert other_page["summary"]["attempt_count"] == 0

    assert not checked(pg_client.get(f"{prefix}/payouts", headers=owner, params={"status": "succeeded"}))["items"]
    assert pg_client.get(f"{prefix}/payments", headers=owner, params={"limit": 101}).status_code == 422
    with pg_sessions.begin() as session:
        session.get(User, manager_id).is_active = False
    assert pg_client.get(f"{prefix}/payments", headers=manager).status_code == 403
