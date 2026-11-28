from datetime import timedelta
from decimal import Decimal
from hashlib import sha256
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.auth import delivery_qr
from app.models.carpet import Carpet
from app.models.delivery_confirmation import DeliveryConfirmation
from app.models.extra_service import ExtraService
from app.models.order_address import OrderAddress
from app.models.order_item import OrderItem
from app.models.role import Role
from app.models.user import User
from app.models.vendor_extra_service_price import VendorExtraServicePrice
from app.models.vendor_staff import VendorStaff, VendorStaffRole
from test_appointments_postgresql import new_slot, pg_booking, pg_client  # noqa: F401
from app.services.order_policy_service import POLICY_VERSION
from test_facility_quotes_postgresql import checked, draft, facility, inspect, line, send  # noqa: F401
from test_order_operations_postgresql import PASSED_CHECK
from test_payments_postgresql import apply, begin, bind, in_parallel, provider_result
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


def test_paid_order_delivery_requires_assigned_courier_and_customer_receipt(
    facility, pg_client, pg_sessions, monkeypatch,
):
    data, client = facility, pg_client
    customer = headers(data["customer"], "customer")
    owner = headers(data["owner"], "vendor_owner")
    courier = headers(data["courier"], "courier")
    order_path = f"/api/orders/{data['order']}"
    first_item_qr = f"/api/order-items/{data['items'][0]}/delivery-qr"
    second_item_qr = f"/api/order-items/{data['items'][1]}/delivery-qr"

    def order_status():
        return checked(client.get(order_path, headers=customer))["status"]

    with pg_sessions() as session:
        pickup = session.scalar(select(OrderAddress).where(
            OrderAddress.order_id == data["order"], OrderAddress.address_type == "pickup",
        ))
        session.add(OrderAddress(
            order_id=data["order"], address_type="delivery", recipient_name=pickup.recipient_name,
            recipient_phone=pickup.recipient_phone, city_name=pickup.city_name,
            district_name=pickup.district_name, neighborhood=pickup.neighborhood,
            address_line="Kurgusal normal teslimat adresi",
        ))
        other = User(full_name="Atanmamış kurye", phone_number=uuid4().hex[:20], password_hash="unused")
        other.roles.append(session.scalar(select(Role).where(Role.code == "customer")))
        session.add(other)
        session.flush()
        staff = VendorStaff(vendor_id=data["vendor"], user_id=other.id)
        session.add(staff)
        session.flush()
        session.add(VendorStaffRole(staff_id=staff.id, role_code="courier", assigned_by=data["owner"]))
        other_courier = headers(other.id, "courier")
        other_customer = headers(other.id, "customer")
        session.commit()

    with pg_sessions.begin() as session:
        suffix = uuid4().hex[:8]
        extra = ExtraService(code="reorder_" + suffix, name="Tekrar sipariş hizmeti " + suffix)
        session.add(extra)
        session.flush()
        service_id = extra.id
        service_price = VendorExtraServicePrice(
            vendor_id=data["vendor"], extra_service_id=service_id,
            pricing_unit="per_carpet", unit_price=Decimal("25.00"),
        )
        session.add(service_price)
        session.flush()
        service_price_id = service_price.id
        carpet_ids = [session.get(OrderItem, item_id).carpet_id for item_id in data["items"]]
    inspections = inspect(client, data)
    quote = draft(client, data)
    for inspection in inspections:
        checked(line(client, data, quote, inspection), 201)
    checked(client.post(f"/api/quotes/{quote['id']}/items", headers=owner, json={
        "line_type": "extra_service", "description": "Ek hizmet", "order_item_id": data["items"][0],
        "inspection_id": inspections[0]["id"], "extra_service_id": service_id,
        "pricing_unit": "per_carpet", "quantity": "1", "unit_price": "25.00",
    }), 201)
    checked(send(client, data, quote))
    checked(client.post(f"/api/quotes/{quote['id']}/decision", headers=customer, json={
        "decision": "accepted", "terms_version": POLICY_VERSION,
    }))
    assert client.get(order_path + "/reorder", headers=customer).status_code == 409
    slot = new_slot(pg_sessions, data, kind="delivery")
    booking = {"order_id": data["order"], "appointment_type": "delivery", "time_slot_id": slot}
    assert client.post("/api/appointments/", headers=customer, json=booking).status_code == 409
    payment = bind(pg_sessions, begin(pg_sessions, data))
    apply(pg_sessions, provider_result(payment))
    for stage in ("washing", "washed", "drying", "quality_control"):
        checked(client.patch(order_path + f"/status?new_status={stage}", headers=owner))
    for item_id in data["items"]:
        checked(client.post(f"/api/order-items/{item_id}/quality-checks", headers=owner, json=PASSED_CHECK), 201)
    for stage in ("packaged", "ready_for_delivery"):
        checked(client.patch(order_path + f"/status?new_status={stage}", headers=owner))
    assert order_status() == "ready_for_delivery"
    for actor in (owner, courier):
        assert client.patch(order_path + "/status?new_status=out_for_delivery", headers=actor).status_code == 422

    appointment = checked(client.post("/api/appointments/", headers=customer, json=booking), 201)
    appointment_path = f"/api/appointments/{appointment['id']}"
    assignment = {"appointment_id": appointment["id"], "staff_id": data["staff"], "vehicle_id": data["vehicle"]}
    assert client.post("/api/transport-tasks/", headers=owner, json=assignment).status_code == 409
    assert client.patch(appointment_path + "/status", headers=customer, json={"status": "confirmed"}).status_code == 403
    checked(client.patch(appointment_path + "/status", headers=owner, json={"status": "confirmed"}))

    def assign():
        task = checked(client.post("/api/transport-tasks/", headers=owner, json=assignment), 201)
        return f"/api/transport-tasks/{task['id']}"

    def change_task(path, actor, status):
        return client.patch(path + "/status", headers=actor, json={"status": status})

    first_task = assign()
    assert client.post(first_item_qr, headers=customer).status_code == 409
    assert not checked(client.get(first_task + "/context", headers=owner))["can_record_delivery"]
    context = checked(client.get(first_task + "/context", headers=courier))
    assert context["can_record_delivery"] and not context["can_record_return"]
    assert context["address"]["address_line"] == "Kurgusal normal teslimat adresi"
    assert client.get(first_task + "/context", headers=other_courier).status_code == 404
    assert change_task(first_task, other_courier, "in_progress").status_code == 404
    assert change_task(first_task, owner, "in_progress").status_code == 403
    checked(change_task(first_task, courier, "in_progress"))
    assert order_status() == "out_for_delivery"
    old_qr = checked(client.post(first_item_qr, headers=customer))["qr_payload"]
    assert client.patch(appointment_path + "/status", headers=customer, json={"status": "cancelled"}).status_code == 409

    checked(change_task(first_task, owner, "cancelled"))
    assert order_status() == "ready_for_delivery"
    assert checked(client.get(appointment_path, headers=customer))["status"] == "confirmed"

    second_task = assign()
    checked(change_task(second_task, courier, "in_progress"))
    confirmation_path = second_task + "/delivery-confirmations"
    assert client.post(first_item_qr, headers=headers(data["owner"], "customer")).status_code == 403
    assert client.post(first_item_qr, headers=other_customer).status_code == 404
    assert client.get(confirmation_path, headers=other_courier).status_code == 404
    assert checked(client.get(confirmation_path, headers=customer)) == []
    assert client.post(confirmation_path, headers=courier, json={"qr_payload": old_qr}).status_code == 409
    assert client.post(first_task + "/delivery-confirmations", headers=courier,
                       json={"qr_payload": old_qr}).status_code == 409

    with monkeypatch.context() as expired:
        expired.setattr(delivery_qr, "QR_LIFETIME", timedelta(minutes=-1))
        expired_payload = checked(client.post(first_item_qr, headers=customer))["qr_payload"]
    assert client.post(confirmation_path, headers=courier, json={"qr_payload": expired_payload}).status_code == 409
    access_token = customer["Authorization"].split(" ", 1)[1]
    assert client.post(confirmation_path, headers=courier, json={
        "qr_payload": delivery_qr.QR_PREFIX + access_token,
    }).status_code == 409

    qr_response = client.post(first_item_qr, headers=customer)
    qr = checked(qr_response)
    assert qr_response.headers["Cache-Control"] == "private, no-store"
    assert qr["transport_task_id"] == int(second_task.rsplit("/", 1)[1])
    assert qr["order_item_id"] == data["items"][0] and qr["expires_at"]
    unauthenticated = {"Authorization": "Bearer " + qr["qr_payload"].removeprefix(delivery_qr.QR_PREFIX)}
    assert client.get("/api/users/me", headers=unauthenticated).status_code == 401
    body = {"qr_payload": qr["qr_payload"]}
    alternate_qr = checked(client.post(first_item_qr, headers=customer))["qr_payload"]
    remaining_qr = checked(client.post(second_item_qr, headers=customer))["qr_payload"]
    assert client.post(confirmation_path, headers=owner, json=body).status_code == 403
    assert client.post(confirmation_path, headers=other_courier, json=body).status_code == 404

    replies = in_parallel(lambda: client.post(confirmation_path, headers=courier, json=body))
    assert sorted(response.status_code for response in replies) == [200, 201]
    record = replies[0].json()
    assert replies[1].json() == record
    assert record["delivery_type"] == "delivery" and record["confirmation_method"] == "qr"
    assert record["order_item_id"] == data["items"][0]
    assert "proof_reference" not in record and "qr_payload" not in record
    assert client.post(confirmation_path, headers=courier, json={"qr_payload": alternate_qr}).status_code == 409
    assert client.post(first_item_qr, headers=customer).status_code == 409
    for reader in (customer, owner, courier):
        assert checked(client.get(confirmation_path, headers=reader)) == [record]
    assert client.put(order_path + "/receipt", headers=customer).status_code == 409
    assert change_task(second_task, owner, "completed").status_code == 403
    assert change_task(second_task, other_courier, "completed").status_code == 404
    checked(change_task(second_task, courier, "completed"))
    assert client.post(confirmation_path, headers=courier, json={"qr_payload": remaining_qr}).status_code == 409
    assert checked(client.post(confirmation_path, headers=courier, json=body)) == record
    assert client.post(second_item_qr, headers=customer).status_code == 409
    assert change_task(second_task, courier, "completed").status_code == 409
    assert checked(client.get(appointment_path, headers=customer))["status"] == "completed"
    for actor in (owner, courier):
        assert client.patch(order_path + "/status?new_status=delivered", headers=actor).status_code == 422
    assert order_status() == "out_for_delivery"
    history = checked(client.get(second_task + "/history", headers=courier))
    assert [entry["new_status"] for entry in history] == ["assigned", "in_progress", "completed"]
    assert client.put(order_path + "/receipt", headers=owner).status_code == 403
    assert client.put(order_path + "/receipt", headers=headers(data["owner"], "customer")).status_code == 404
    review_path = order_path + "/review"
    review_payload = {"rating": 5, "review_text": "Temiz ve zamanında teslim."}
    assert client.post(review_path, headers=customer, json=review_payload).status_code == 409
    for _ in range(2):
        assert checked(client.put(order_path + "/receipt", headers=customer))["status"] == "delivered"
    review = checked(client.post(review_path, headers=customer, json=review_payload), 201)
    assert checked(client.post(review_path, headers=customer, json=review_payload), 201) == review
    assert client.post(review_path, headers=customer, json={"rating": 1}).status_code == 409
    public = checked(client.get(f"/api/vendors/{data['vendor']}/reviews"))["items"]
    assert len(public) == 1 and public[0]["rating"] == 5
    assert "customer_id" not in public[0] and "order_id" not in public[0]
    notices = checked(client.get("/api/notifications", headers=customer))["items"]
    titles = [row["title"] for row in notices if row["order_id"] == data["order"]]
    for title in ("Halılar tesise ulaştı", "Halılar yıkamaya alındı", "Halılar kurutma aşamasında",
                  "Kalite kontrol başladı", "Kalite kontrol tamamlandı", "Teslimat randevusu onaylandı",
                  "Teslim onayı kaydedildi"):
        assert titles.count(title) == 1, titles
    assert "Firma personeli adresinize geliyor" not in titles

    response = client.get(order_path + "/reorder", headers=customer)
    reorder = checked(response)
    assert response.headers["Cache-Control"] == "private, no-store"
    assert reorder["source_order_id"] == data["order"] and reorder["vendor_id"] == data["vendor"]
    assert len(reorder["items"]) == 2 and reorder["archived_carpet_ids"] == []
    assert reorder["items"][0]["extra_service_ids"] == [service_id]
    assert client.get(order_path + "/reorder", headers=other_customer).status_code == 404
    with pg_sessions.begin() as session:
        session.get(VendorExtraServicePrice, service_price_id).is_active = False
        session.get(Carpet, carpet_ids[1]).is_active = False
    refreshed = checked(client.get(order_path + "/reorder", headers=customer))
    assert refreshed["archived_carpet_ids"] == [carpet_ids[1]]
    assert len(refreshed["items"]) == 1
    assert refreshed["items"][0]["extra_service_ids"] == []
    assert refreshed["items"][0]["unavailable_extra_service_ids"] == [service_id]

    with pg_sessions() as session:
        assert session.scalar(text(
            "SELECT count(*) FROM order_status_history WHERE order_id = :order_id AND new_status = 'delivered'"
        ), {"order_id": data["order"]}) == 1
        evidence = session.get(DeliveryConfirmation, record["id"])
        assert evidence.recipient_user_id == data["customer"]
        assert evidence.proof_reference == "sha256:" + sha256(qr["qr_payload"].encode()).hexdigest()
        with pytest.raises(DBAPIError, match="Teslimat doğrulama kaydı değiştirilemez"):
            session.execute(text("DELETE FROM delivery_confirmations WHERE id = :id"), {"id": evidence.id})
        session.rollback()
