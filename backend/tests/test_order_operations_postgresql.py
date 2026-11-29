from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select

from app.models.order import Order
from app.models.payment import Payment, PaymentEvent
from app.models.user import User
from app.models.vendor_staff import VendorStaff, VendorStaffRole
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_evidence_postgresql import media_store, upload  # noqa: F401
from test_facility_quotes_postgresql import checked, facility  # noqa: F401
from test_payments_postgresql import apply, begin, bind, decide_quote, provider_result
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


PASSED_CHECK = {
    "overall_result": "passed",
    "odor_result": "acceptable",
    "moisture_result": "dry",
    "physical_condition_result": "unchanged",
}


def queue_path(data):
    return f"/api/orders/vendor/{data['vendor']}/operations"


def change_status(client, data, actor, status):
    return client.patch(f"/api/orders/{data['order']}/status", headers=actor, params={"new_status": status})


def add_staff(session, data, role):
    user = User(full_name="Tesis görevlisi", phone_number=uuid4().hex[:20], password_hash="unused")
    session.add(user)
    session.flush()
    staff = VendorStaff(vendor_id=data["vendor"], user_id=user.id)
    session.add(staff)
    session.flush()
    session.add(VendorStaffRole(staff_id=staff.id, role_code=role, assigned_by=data["owner"]))
    return user.id


def test_operations_require_verified_payment_event_even_if_order_and_payment_look_paid(facility, pg_client, pg_sessions):
    data = facility
    owner = headers(data["owner"], "vendor_owner")
    decide_quote(pg_client, data)
    waiting = checked(pg_client.get(queue_path(data), headers=owner))["items"][0]
    assert waiting["status"] == "awaiting_payment"
    assert waiting["quote_accepted"] and not waiting["payment_verified"]
    assert waiting["allowed_next_statuses"] == []
    assert change_status(pg_client, data, owner, "washing").status_code == 422

    payment = bind(pg_sessions, begin(pg_sessions, data))
    with pg_sessions() as session:
        stored = session.get(Payment, payment.id)
        stored.status = "succeeded"
        stored.paid_at = stored.verified_at = datetime.now(timezone.utc)
        session.flush()
        session.get(Order, data["order"]).status = "paid"
        session.add(PaymentEvent(
            payment_id=stored.id, provider=stored.provider, provider_event_id=uuid4().hex,
            event_type="succeeded", payload={},
        ))
        session.commit()

    row = checked(pg_client.get(queue_path(data), headers=owner))["items"][0]
    assert row["status"] == "paid" and row["quote_accepted"] and not row["payment_verified"]
    assert row["allowed_next_statuses"] == []
    response = change_status(pg_client, data, owner, "washing")
    assert response.status_code == 422
    assert "doğrulanmış ödeme" in response.json()["detail"]


def test_verified_operations_follow_active_roles_and_show_carpet_evidence(facility, pg_client, pg_sessions, media_store):
    data, client = facility, pg_client
    owner = headers(data["owner"], "vendor_owner")
    path = queue_path(data)
    assert client.get(path).status_code == 401
    assert client.get(path, headers=headers(data["customer"], "customer")).status_code == 403
    assert client.get(path, headers=headers(data["courier"], "courier")).status_code == 404
    assert client.get(path, headers=headers(data["customer"], "vendor_owner")).status_code == 404

    decide_quote(client, data)
    apply(pg_sessions, provider_result(bind(pg_sessions, begin(pg_sessions, data))))
    with pg_sessions() as session:
        operations_id = add_staff(session, data, "operations_staff")
        quality_id = add_staff(session, data, "quality_control")
        session.get(Order, data["orders"][1]).status = "under_inspection"
        session.commit()

    operations = headers(operations_id, "operations_staff")
    quality = headers(quality_id, "quality_control")
    page = checked(client.get(path, headers=owner, params={"limit": 1}))
    assert page["has_more"]
    last_page = checked(client.get(path, headers=owner, params={"limit": 1, "offset": 1}))
    assert not last_page["has_more"]
    assert {page["items"][0]["order_id"], last_page["items"][0]["order_id"]} == set(data["orders"])
    assert client.get(path, headers=owner, params={"status": "price_rejected"}).status_code == 422
    assert checked(client.get(path, headers=owner, params={"status": "rework"}))["items"] == []

    checked(upload(client, data, data["owner"], phase="before"), 201)
    response = client.get(path, headers=operations, params={"status": "paid"})
    paid = checked(response)["items"][0]
    assert response.headers["cache-control"] == "no-store"
    assert paid["quote_accepted"] and paid["payment_verified"] and paid["allowed_next_statuses"] == ["washing"]
    first, second = paid["carpets"]
    assert first["order_item_id"] == data["items"][0] and first["has_before_photo"] and not first["has_after_photo"]
    assert not second["has_before_photo"]
    assert client.get(first["qr_url"], headers=operations).headers["content-type"] == "image/png"

    assert change_status(client, data, quality, "washing").status_code == 403
    for state in ("washing", "stain_treatment", "washed", "drying"):
        checked(change_status(client, data, operations, state))
    assert change_status(client, data, operations, "quality_control").status_code == 403
    checked(change_status(client, data, quality, "quality_control"))
    checked(upload(client, data, data["owner"], phase="after"), 201)
    row = checked(client.get(path, headers=quality, params={"status": "quality_control"}))["items"][0]
    assert row["carpets"][0]["has_after_photo"]
    assert row["allowed_next_statuses"] == ["rework"]
    assert [carpet["quality_result"] for carpet in row["carpets"]] == [None, None]
    response = change_status(client, data, quality, "packaged")
    assert response.status_code == 422 and "her halı" in response.json()["detail"]
    first_check, second_check = [f"/api/order-items/{item}/quality-checks" for item in data["items"]]
    checked(client.post(first_check, headers=quality, json=PASSED_CHECK), 201)
    checked(client.post(second_check, headers=quality, json=PASSED_CHECK | {
        "overall_result": "failed", "moisture_result": "damp",
    }), 201)
    row = checked(client.get(path, headers=quality, params={"status": "quality_control"}))["items"][0]
    assert [carpet["quality_result"] for carpet in row["carpets"]] == ["passed", "failed"]
    assert row["allowed_next_statuses"] == ["rework"]
    assert change_status(client, data, quality, "packaged").status_code == 422
    assert change_status(client, data, operations, "packaged").status_code == 403
    assert change_status(client, data, operations, "ready_for_delivery").status_code == 422

    checked(change_status(client, data, quality, "rework"))
    assert change_status(client, data, quality, "packaged").status_code == 422
    for state in ("washing", "washed", "drying"):
        checked(change_status(client, data, operations, state))
    checked(change_status(client, data, quality, "quality_control"))
    checked(client.post(second_check, headers=quality, json=PASSED_CHECK), 201)
    assert change_status(client, data, quality, "packaged").status_code == 422
    checked(client.post(first_check, headers=quality, json=PASSED_CHECK), 201)
    row = checked(client.get(path, headers=quality, params={"status": "quality_control"}))["items"][0]
    assert [carpet["quality_result"] for carpet in row["carpets"]] == ["passed", "passed"]
    assert row["allowed_next_statuses"] == ["rework", "packaged"]
    checked(change_status(client, data, quality, "packaged"))
    checked(change_status(client, data, operations, "ready_for_delivery"))

    with pg_sessions() as session:
        membership = session.scalar(select(VendorStaff).where(VendorStaff.user_id == operations_id))
        membership.is_active = False
        membership.left_at = datetime.now(timezone.utc)
        session.commit()
    assert client.get(path, headers=operations).status_code == 404
