from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.models.admin_audit_log import AdminAuditLog
from app.models.appointment import Appointment
from app.models.order import Order
from app.models.role import Role
from app.models.transport_task import TransportTask
from app.models.user import User
from test_appointments_postgresql import make_confirmed_task, pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked, facility  # noqa: F401
from test_payments_postgresql import apply, begin, bind, decide_quote, provider_result
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


PATH = "/api/admin/orders"


@pytest.fixture()
def admin(pg_sessions):
    with pg_sessions() as session:
        user = User(full_name="Test Yönetici", phone_number=uuid4().hex[:20], password_hash="unused")
        user.roles.append(session.scalar(select(Role).where(Role.code == "admin")))
        session.add(user)
        session.flush()
        user_id = user.id
        session.commit()
        return user_id, headers(user_id, "admin")


def test_admin_cancel_releases_booking_and_audits_once(admin, pg_booking, pg_client, pg_sessions):
    admin_id, token = admin
    appointment_id, task_id = make_confirmed_task(pg_sessions, pg_booking)
    order_id = pg_booking["orders"][0]
    url = f"{PATH}/{order_id}/cancel"
    body = {"reason": "  Müşterinin onaylı iptal talebi.  "}
    assert pg_client.patch(url, headers=headers(pg_booking["customer"], "customer"), json=body).status_code == 403
    assert pg_client.patch(url, headers=token, json={"reason": " "}).status_code == 422
    for _ in range(2):
        assert checked(pg_client.patch(url, headers=token, json=body))["status"] == "cancelled"
    with pg_sessions() as session:
        assert session.get(Appointment, appointment_id).status == "cancelled"
        assert session.get(TransportTask, task_id).status == "cancelled"
        records = session.scalars(select(AdminAuditLog).where(
            AdminAuditLog.actor_user_id == admin_id, AdminAuditLog.action_type == "order_cancelled",
            AdminAuditLog.resource_id == order_id,
        )).all()
        assert len(records) == 1 and records[0].details["reason"] == "Müşterinin onaylı iptal talebi."


def test_admin_list_is_private_paginated_and_searches_real_orders(admin, pg_booking, pg_client, pg_sessions):
    admin_id, token = admin
    first, second = pg_booking["orders"]
    url = f"{PATH}/{first}"
    for path in (PATH, url):
        assert pg_client.get(path).status_code == 401
        assert pg_client.get(path, headers=headers(pg_booking["customer"], "customer")).status_code == 403
        assert pg_client.get(path, headers=headers(pg_booking["owner"], "vendor_owner")).status_code == 403
        assert pg_client.get(path, headers=headers(pg_booking["customer"], "admin")).status_code == 403

    with pg_sessions() as session:
        session.get(User, pg_booking["customer"]).full_name = "IŞIL ÖZ"
        order = session.get(Order, first)
        order.order_number = f"SIP-%-#{second}"
        order_number = order.order_number
        session.commit()

    response = pg_client.get(PATH, headers=token, params={"q": " ışıl öz ", "status": "pickup_scheduled", "limit": 1})
    assert response.headers["Cache-Control"] == "no-store"
    page = checked(response)
    assert page["items"][0]["id"] == second and page["has_more"]
    page = checked(pg_client.get(PATH, headers=token, params={
        "q": "ışıl öz", "limit": 1, "offset": 1,
    }))
    assert page["items"][0]["id"] == first and not page["has_more"]
    assert page["items"][0]["vendor_name"] == "SQL Test Firması"
    assert page["items"][0]["amount"] is None and page["items"][0]["payment_status"] is None
    for query, ids in [(f"#{second}", [second]), ("%", [first]), (order_number.lower(), [first])]:
        rows = checked(pg_client.get(PATH, headers=token, params={"q": query}))["items"]
        assert [row["id"] for row in rows] == ids
    assert checked(pg_client.get(PATH, headers=token, params={"q": "ışıl öz", "status": "delivered"}))["items"] == []
    assert pg_client.get(PATH, headers=token, params={"limit": 101}).status_code == 422
    assert pg_client.get(f"{PATH}/{2**63 - 1}", headers=token).status_code == 404

    _, task_id = make_confirmed_task(pg_sessions, pg_booking)
    courier = headers(pg_booking["courier"], "courier")
    checked(pg_client.patch(f"/api/transport-tasks/{task_id}/status", headers=courier, json={"status": "in_progress"}))
    detail = pg_client.get(url, headers=token)
    assert detail.headers["Cache-Control"] == "no-store"
    assert [(event["kind"], event["status"]) for event in checked(detail)["history"]] == [
        ("transport", "in_progress"), ("transport", "assigned"), ("order", "created"),
    ]
    with pg_sessions() as session:
        user = session.get(User, admin_id)
        user.roles.clear()
        session.commit()
    for path in (PATH, url):
        assert pg_client.get(path, headers=token).status_code == 403


def test_admin_detail_shows_quote_and_verified_payment_from_own_order(admin, facility, pg_client, pg_sessions):
    _, token = admin
    order_path = f"{PATH}/{facility['order']}"
    decision = decide_quote(pg_client, facility)
    payment = bind(pg_sessions, begin(pg_sessions, facility))
    processing = checked(pg_client.get(order_path, headers=token))
    assert processing["amount"] == "447.30"
    assert Decimal(processing["amount"]) == Decimal(str(decision["total_amount"]))
    assert processing["quote_type"] == "final" and processing["currency"] == "TRY"
    assert processing["payment_status"] == "processing" and not processing["payment_verified"]
    assert all(event["kind"] != "payment" for event in processing["history"])
    apply(pg_sessions, provider_result(payment))

    detail = checked(pg_client.get(order_path, headers=token))
    assert detail["status"] == "paid"
    assert detail["payment_status"] == "succeeded" and detail["payment_verified"]
    assert [(item["declared_name"], item["declared_sqm"]) for item in detail["carpets"]] == [
        ("Salon", "6.000000"), ("Koridor", "6.000000"),
    ]
    assert [(event["kind"], event["status"]) for event in detail["history"]] == [
        ("payment", "verified"), ("decision", "accepted"), ("quote", "final"), ("order", "created"),
    ]
    assert "provider_payment_id" not in detail and "addresses" not in detail
    other = checked(pg_client.get(f"{PATH}/{facility['orders'][1]}", headers=token))
    assert not other["payment_verified"] and other["payment_status"] is None
