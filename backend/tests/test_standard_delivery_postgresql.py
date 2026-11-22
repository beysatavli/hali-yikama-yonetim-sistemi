from uuid import uuid4

from sqlalchemy import select, text

from app.models.order_address import OrderAddress
from app.models.user import User
from app.models.vendor_staff import VendorStaff, VendorStaffRole
from test_appointments_postgresql import new_slot, pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked, facility  # noqa: F401
from test_payments_postgresql import apply, begin, bind, decide_quote, provider_result
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


def test_paid_order_delivery_requires_assigned_courier_and_customer_receipt(facility, pg_client, pg_sessions):
    data, client = facility, pg_client
    customer = headers(data["customer"], "customer")
    owner = headers(data["owner"], "vendor_owner")
    courier = headers(data["courier"], "courier")
    order_path = f"/api/orders/{data['order']}"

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
        session.add(other)
        session.flush()
        staff = VendorStaff(vendor_id=data["vendor"], user_id=other.id)
        session.add(staff)
        session.flush()
        session.add(VendorStaffRole(staff_id=staff.id, role_code="courier", assigned_by=data["owner"]))
        other_courier = headers(other.id, "courier")
        session.commit()

    decide_quote(client, data)
    slot = new_slot(pg_sessions, data, kind="delivery")
    booking = {"order_id": data["order"], "appointment_type": "delivery", "time_slot_id": slot}
    assert client.post("/api/appointments/", headers=customer, json=booking).status_code == 409
    payment = bind(pg_sessions, begin(pg_sessions, data))
    apply(pg_sessions, provider_result(payment))
    for stage in ("washing", "washed", "drying", "quality_control", "packaged", "ready_for_delivery"):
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
    assert not checked(client.get(first_task + "/context", headers=owner))["can_record_delivery"]
    context = checked(client.get(first_task + "/context", headers=courier))
    assert context["can_record_delivery"] and not context["can_record_return"]
    assert context["address"]["address_line"] == "Kurgusal normal teslimat adresi"
    assert client.get(first_task + "/context", headers=other_courier).status_code == 404
    assert change_task(first_task, other_courier, "in_progress").status_code == 404
    assert change_task(first_task, owner, "in_progress").status_code == 403
    checked(change_task(first_task, courier, "in_progress"))
    assert order_status() == "out_for_delivery"
    assert client.patch(appointment_path + "/status", headers=customer, json={"status": "cancelled"}).status_code == 409

    checked(change_task(first_task, owner, "cancelled"))
    assert order_status() == "ready_for_delivery"
    assert checked(client.get(appointment_path, headers=customer))["status"] == "confirmed"

    second_task = assign()
    checked(change_task(second_task, courier, "in_progress"))
    assert client.put(order_path + "/receipt", headers=customer).status_code == 409
    assert change_task(second_task, owner, "completed").status_code == 403
    assert change_task(second_task, other_courier, "completed").status_code == 404
    checked(change_task(second_task, courier, "completed"))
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
    assert sum(row["title"] == "Teslim onayı kaydedildi" and row["order_id"] == data["order"] for row in notices) == 1
    with pg_sessions() as session:
        assert session.scalar(text(
            "SELECT count(*) FROM order_status_history WHERE order_id = :order_id AND new_status = 'delivered'"
        ), {"order_id": data["order"]}) == 1
