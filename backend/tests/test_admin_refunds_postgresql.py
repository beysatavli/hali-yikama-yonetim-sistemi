from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select

from app.models.admin_audit_log import AdminAuditLog
from app.models.payment import Refund
from app.models.user import User
from app.services.demo_payment_service import DEMO_PAYMENT_PROVIDER
from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked, facility  # noqa: F401
from test_payments_postgresql import apply, begin, bind, decide_quote, provider_result
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


PATH = "/api/admin/refunds"


def test_admin_refunds_read_real_partial_records_with_permissions(admin, facility, pg_client, pg_sessions):
    admin_id, token = admin
    q = f"#{facility['order']}"
    assert checked(pg_client.get(PATH, headers=token, params={"q": q}))["items"] == []
    decide_quote(pg_client, facility)
    payment = bind(pg_sessions, begin(pg_sessions, facility))
    apply(pg_sessions, provider_result(payment))
    with pg_sessions() as session:
        records = [
            Refund(payment_id=payment.id, requested_by=admin_id, amount=Decimal(amount), reason=reason)
            for amount, reason in [("100.00", "Kurgusal bekleyen iade"), ("75.25", "Kurgusal kısmi iade")]
        ]
        session.add_all(records)
        session.flush()
        pending, completed = records
        completed.status = "succeeded"
        completed.provider_refund_id = "synthetic-refund-identifier"
        completed.refunded_at = completed.verified_at = datetime.now(timezone.utc)
        pending_id, completed_id = pending.id, completed.id
        session.commit()

    detail_path = f"{PATH}/{completed_id}"
    customer = headers(facility["customer"], "customer")
    vendor = headers(facility["owner"], "vendor_owner")
    for path in (PATH, detail_path):
        assert pg_client.get(path).status_code == 401
        assert pg_client.get(path, headers=customer).status_code == 403
        assert pg_client.get(path, headers=vendor).status_code == 403
    assert pg_client.post(PATH, headers=token, json={}).status_code == 422

    response = pg_client.get(PATH, headers=token, params={"limit": 1, "q": q})
    assert response.headers["Cache-Control"] == "no-store"
    page = checked(response)
    assert page["has_more"] and page["items"][0]["id"] == completed_id
    item = page["items"][0]
    assert item["status"] == "succeeded" and item["amount"] == "75.25" and item["refunded_at"]
    assert item["payment_id"] == payment.id and item["order_id"] == facility["order"]
    assert "reason" not in item
    last = checked(pg_client.get(PATH, headers=token, params={"q": q, "offset": 1, "limit": 1}))
    assert not last["has_more"] and last["items"][0]["id"] == pending_id
    assert last["items"][0]["status"] == "pending" and last["items"][0]["refunded_at"] is None
    pending_filter = checked(pg_client.get(PATH, headers=token, params={
        "q": item["order_number"].lower(), "status": "pending",
    }))
    assert [entry["id"] for entry in pending_filter["items"]] == [pending_id]
    assert checked(pg_client.get(PATH, headers=token, params={"q": q, "status": "failed"}))["items"] == []
    assert pg_client.get(PATH, headers=token, params={"status": "unknown"}).status_code == 422
    assert pg_client.get(f"{PATH}/{2**63 - 1}", headers=token).status_code == 404

    response = pg_client.get(detail_path, headers=token)
    assert response.headers["Cache-Control"] == "no-store"
    detail = checked(response)
    assert detail["reason"] == "Kurgusal kısmi iade"
    assert detail["payment_amount"] == "447.30" and detail["provider"] == payment.provider
    assert set(detail) == set(item) | {"reason", "payment_amount", "provider", "updated_at"}

    with pg_sessions() as session:
        session.get(User, admin_id).is_active = False
        session.commit()
    for path in (PATH, detail_path):
        assert pg_client.get(path, headers=token).status_code == 403


def test_admin_refund_request_and_demo_resolution(admin, facility, pg_client, pg_sessions, monkeypatch):
    admin_id, token = admin
    customer = headers(facility["customer"], "customer")
    decide_quote(pg_client, facility)
    payment = bind(pg_sessions, begin(pg_sessions, facility, DEMO_PAYMENT_PROVIDER))
    body = {"payment_id": payment.id, "amount": "100.00", "reason": "Kısmi iade", "idempotency_key": str(uuid4())}
    assert pg_client.post(PATH, headers=customer, json=body).status_code == 403
    assert pg_client.post(PATH, headers=token, json=body).status_code == 404
    apply(pg_sessions, provider_result(payment))

    refund = checked(pg_client.post(PATH, headers=token, json=body), 201)
    assert (refund["status"], refund["amount"]) == ("pending", "100.00")
    assert checked(pg_client.post(PATH, headers=token, json=body)) == refund
    assert pg_client.post(PATH, headers=token, json=body | {"amount": "75.00"}).status_code == 409
    over = body | {"amount": "350.00", "idempotency_key": str(uuid4())}
    assert pg_client.post(PATH, headers=token, json=over).status_code == 409
    result_path = f"{PATH}/{refund['id']}/demo-result"
    result = {"outcome": "failed"}
    assert pg_client.post(result_path, headers=token, json=result).status_code == 404
    monkeypatch.setattr("app.routes.admin_refunds.is_demo_database", lambda url: True)
    assert checked(pg_client.post(result_path, headers=token, json=result))["status"] == "failed"
    retry = checked(pg_client.post(PATH, headers=token, json=over), 201)
    result_path = f"{PATH}/{retry['id']}/demo-result"
    for _ in range(2):
        completed = checked(pg_client.post(result_path, headers=token, json={"outcome": "succeeded"}))
        assert completed["status"] == "succeeded" and completed["refunded_at"]
    assert pg_client.post(result_path, headers=token, json={"outcome": "failed"}).status_code == 409
    assert pg_client.patch(f"{PATH}/{retry['id']}/cancel", headers=token).status_code == 409
    waiting = checked(pg_client.post(PATH, headers=token, json=body | {
        "amount": "90.00", "idempotency_key": str(uuid4()),
    }), 201)
    for _ in range(2):
        assert checked(pg_client.patch(f"{PATH}/{waiting['id']}/cancel", headers=token))["status"] == "cancelled"
    assert pg_client.post(PATH, headers=token, json=body | {
        "amount": "97.30", "idempotency_key": str(uuid4()),
    }).status_code == 201
    history = checked(pg_client.get(f"{PATH}/{retry['id']}/history", headers=token))
    assert [row["new_status"] for row in history["items"]] == ["succeeded", "processing", "pending"]
    with pg_sessions() as session:
        records = session.scalars(select(AdminAuditLog).where(
            AdminAuditLog.actor_user_id == admin_id, AdminAuditLog.resource_type == "refund",
        ).order_by(AdminAuditLog.id)).all()
        assert [row.action_type for row in records] == [
            "refund_requested", "demo_refund_resolved", "refund_requested", "demo_refund_resolved",
            "refund_requested", "refund_cancelled", "refund_requested",
        ]
