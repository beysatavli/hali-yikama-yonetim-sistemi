from sqlalchemy import select

from app.models.order_address import OrderAddress
from test_appointments_postgresql import new_slot, pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked, draft, facility, inspect, line, send  # noqa: F401
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


def test_rejected_quote_return_closes_with_customer_confirmation(facility, pg_client, pg_sessions):
    data, client = facility, pg_client
    customer = headers(data["customer"], "customer")
    owner = headers(data["owner"], "vendor_owner")
    courier = headers(data["courier"], "courier")
    order_id = data["order"]
    order_path = f"/api/orders/{order_id}"
    assert client.get(f"/api/orders/vendor/{data['vendor']}", headers=courier).status_code == 404

    def order_status():
        return checked(client.get(order_path, headers=customer))["status"]

    def assign(appointment_id):
        return checked(client.post("/api/transport-tasks/", headers=owner, json={
            "appointment_id": appointment_id, "staff_id": data["staff"], "vehicle_id": data["vehicle"],
        }), 201)

    inspections = inspect(client, data)
    quote = draft(client, data)
    for inspection in inspections:
        checked(line(client, data, quote, inspection), 201)
    checked(send(client, data, quote))
    checked(client.post(f"/api/quotes/{quote['id']}/decision", headers=customer, json={"decision": "rejected"}))
    assert order_status() == "price_rejected"
    assert client.patch(order_path + "/status?new_status=return_scheduled", headers=owner).status_code == 422
    assert client.patch(order_path + "/status?new_status=washing", headers=owner).status_code == 422

    with pg_sessions() as session:
        pickup = session.scalar(select(OrderAddress).where(
            OrderAddress.order_id == order_id, OrderAddress.address_type == "pickup",
        ))
        session.add(OrderAddress(
            order_id=order_id, address_type="delivery", recipient_name=pickup.recipient_name,
            recipient_phone=pickup.recipient_phone, city_name=pickup.city_name, district_name=pickup.district_name,
            neighborhood=pickup.neighborhood, address_line="Örnek teslim adresi 4",
        ))
        session.commit()
    slot = new_slot(pg_sessions, data, kind="return")
    replacement_slot = new_slot(pg_sessions, data, kind="return")
    first = checked(client.post("/api/appointments/", headers=customer, json={
        "order_id": order_id, "appointment_type": "return", "time_slot_id": slot,
    }), 201)
    first_path = f"/api/appointments/{first['id']}"
    assert client.patch(first_path + "/status", headers=customer, json={"status": "confirmed"}).status_code == 403
    checked(client.patch(first_path + "/status", headers=owner, json={"status": "confirmed"}))
    assert order_status() == "return_scheduled"
    first_task = assign(first["id"])

    replacement = checked(client.post(first_path + "/reschedule", headers=owner, json={
        "time_slot_id": replacement_slot,
    }), 201)
    assert replacement["proposal_source"] == "vendor"
    assert order_status() == "price_rejected"
    assert checked(client.get(f"/api/transport-tasks/{first_task['id']}", headers=owner))["status"] == "cancelled"
    replacement_path = f"/api/appointments/{replacement['id']}"
    checked(client.patch(replacement_path + "/status", headers=customer, json={"status": "confirmed"}))
    assert order_status() == "return_scheduled"
    task = assign(replacement["id"])
    task_path = f"/api/transport-tasks/{task['id']}"
    assert not checked(client.get(task_path + "/context", headers=owner))["can_record_return"]
    context = checked(client.get(task_path + "/context", headers=courier))
    assert context["can_record_return"]
    assert context["address"]["address_line"] == "Örnek teslim adresi 4"

    assert client.patch(task_path + "/status", headers=owner, json={"status": "in_progress"}).status_code == 403
    checked(client.patch(task_path + "/status", headers=courier, json={"status": "in_progress"}))
    assert order_status() == "returning"
    qr = checked(client.post(f"/api/order-items/{data['items'][0]}/delivery-qr", headers=customer))
    confirmation_path = task_path + "/delivery-confirmations"
    record = checked(client.post(confirmation_path, headers=courier, json={"qr_payload": qr["qr_payload"]}), 201)
    assert record["delivery_type"] == "return"
    assert record["transport_task_id"] == task["id"] and record["order_item_id"] == data["items"][0]
    assert client.patch(replacement_path + "/status", headers=customer, json={"status": "cancelled"}).status_code == 409
    assert client.patch(task_path + "/status", headers=owner, json={"status": "completed"}).status_code == 403
    checked(client.patch(task_path + "/status", headers=courier, json={"status": "completed"}))
    assert checked(client.get(replacement_path, headers=customer))["status"] == "completed"
    assert order_status() == "returning"
    for actor in (owner, courier):
        assert client.patch(order_path + "/status?new_status=returned", headers=actor).status_code == 422
    history = checked(client.get(task_path + "/history", headers=courier))
    assert [entry["new_status"] for entry in history] == ["assigned", "in_progress", "completed"]
    assert checked(client.put(order_path + "/receipt", headers=customer))["status"] == "returned"
    assert order_status() == "returned"
    assert checked(client.get(confirmation_path, headers=customer)) == [record]
