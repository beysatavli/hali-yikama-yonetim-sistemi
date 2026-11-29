from datetime import datetime, timezone
from decimal import Decimal

from app.models.payment import Payment
from app.models.user import User
from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked, facility  # noqa: F401
from test_payments_postgresql import apply, begin, bind, decide_quote, provider_result
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


PATH = "/api/admin/payments"


def test_admin_payment_totals_count_verified_transactions_once(admin, facility, pg_client, pg_sessions):
    _, token = admin
    q = f"#{facility['order']}"
    decide_quote(pg_client, facility)
    pending = begin(pg_sessions, facility)
    assert pg_client.get(PATH).status_code == 401
    assert pg_client.get(PATH, headers=headers(facility["customer"], "customer")).status_code == 403
    assert pg_client.get(PATH, headers=headers(facility["owner"], "vendor_owner")).status_code == 403
    assert pg_client.post(PATH, headers=token, json={}).status_code == 405
    current = checked(pg_client.get(PATH, headers=token, params={"q": q, "status": "pending"}))
    assert current["items"][0]["id"] == pending.id and current["summary"]["verified_count"] == 0
    assert Decimal(current["summary"]["gross_collected"]) == 0

    first = bind(pg_sessions, pending)
    apply(pg_sessions, provider_result(first, status="failed"))
    second = bind(pg_sessions, begin(pg_sessions, facility))
    result = provider_result(second)
    apply(pg_sessions, result)
    apply(pg_sessions, result)

    response = pg_client.get(PATH, headers=token, params={"q": q, "limit": 1})
    assert response.headers["Cache-Control"] == "no-store"
    page = checked(response)
    assert page["summary"] == {
        "attempt_count": 2, "verified_count": 1, "gross_collected": "447.30", "currency": "TRY",
    }
    assert page["has_more"] and [row["id"] for row in page["items"]] == [second.id]
    verified = page["items"][0]
    assert verified["status"] == "verified" and verified["paid_at"]
    assert set(verified) == {
        "id", "order_id", "order_number", "customer_name", "vendor_name", "status", "provider",
        "amount", "currency", "created_at", "paid_at",
    }
    last = checked(pg_client.get(PATH, headers=token, params={"q": q, "limit": 1, "offset": 1}))
    assert last["items"][0]["status"] == "failed" and last["items"][0]["paid_at"] is None
    assert not last["has_more"] and last["summary"] == page["summary"]
    outside = checked(pg_client.get(PATH, headers=token, params={"q": q, "offset": 99}))
    assert outside["items"] == [] and outside["summary"] == page["summary"]
    for status, payment_id, gross in (("verified", second.id, "447.30"), ("failed", first.id, "0")):
        matching = checked(pg_client.get(PATH, headers=token, params={"q": q, "status": status}))
        assert [row["id"] for row in matching["items"]] == [payment_id]
        assert matching["summary"]["attempt_count"] == 1
        assert Decimal(matching["summary"]["gross_collected"]) == Decimal(gross)
    empty = checked(pg_client.get(PATH, headers=token, params={"q": "#0"}))
    assert empty["items"] == [] and empty["summary"]["attempt_count"] == 0


def test_admin_payment_excludes_success_without_processed_verified_event(admin, facility, pg_client, pg_sessions):
    admin_id, token = admin
    decide_quote(pg_client, facility)
    attempt = bind(pg_sessions, begin(pg_sessions, facility))
    with pg_sessions() as session:
        payment = session.get(Payment, attempt.id)
        payment.status = "succeeded"
        payment.paid_at = payment.verified_at = datetime.now(timezone.utc)
        session.commit()
    q = f"#{facility['order']}"
    response = checked(pg_client.get(PATH, headers=token, params={"q": q, "status": "unverified"}))
    assert response["items"][0]["status"] == "unverified" and response["items"][0]["paid_at"] is None
    assert response["summary"]["verified_count"] == 0 and Decimal(response["summary"]["gross_collected"]) == 0
    assert checked(pg_client.get(PATH, headers=token, params={"q": q, "status": "verified"}))["items"] == []
    assert pg_client.get(PATH, headers=token, params={"status": "succeeded"}).status_code == 422
    with pg_sessions() as session:
        user = session.get(User, admin_id)
        user.roles.clear()
        session.commit()
    assert pg_client.get(PATH, headers=token).status_code == 403
