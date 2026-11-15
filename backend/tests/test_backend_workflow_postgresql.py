"""Randevu, personel/araç ve SQL 41–44'ün birleşik HTTP sözleşmesi."""

from uuid import uuid4

from app.models.appointment import Appointment
from app.models.order import Order
from test_appointments_postgresql import booking_data, pg_booking  # noqa: F401
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers
from test_vendor_resources import PASSWORD
from test_vendor_resources_postgresql import pg_client  # noqa: F401


def test_registered_courier_completes_customer_appointment_with_single_history(pg_booking, pg_sessions, pg_client):
    data, client = pg_booking, pg_client
    owner = headers(data["owner"], "vendor_owner")
    customer = headers(data["customer"], "customer")
    phone = uuid4().hex[:20]
    registered = client.post("/api/users/", json={
        "full_name": "Birleşik Akış Kuryesi", "phone_number": phone, "password": PASSWORD,
    })
    assert registered.status_code == 200, registered.text
    member = client.post(f"/api/vendor-staff/vendor/{data['vendor']}", headers=owner, json={
        "user_id": registered.json()["id"], "roles": ["courier"],
    })
    assert member.status_code == 201, member.text
    staff_id = member.json()["id"]
    role_id = member.json()["roles"][0]["id"]
    login = client.post("/api/auth/login", json={"phone_number": phone, "password": PASSWORD})
    assert login.status_code == 200, login.text
    assert set(login.json()["user"]["roles"]) == {"customer", "courier"}
    courier = {"Authorization": "Bearer " + login.json()["access_token"]}
    vehicle = client.post(f"/api/vehicles/vendor/{data['vendor']}", headers=owner, json={
        "license_plate": uuid4().hex[:12], "capacity_sqm": "100.000",
    })
    assert vehicle.status_code == 201, vehicle.text
    requested = client.post("/api/appointments/", headers=customer, json=booking_data(data))
    assert requested.status_code == 201, requested.text
    appointment_id = requested.json()["id"]
    appointment_path = f"/api/appointments/{appointment_id}"
    assert client.patch(appointment_path + "/status", headers=customer,
                        json={"status": "confirmed"}).status_code == 403
    confirmed = client.patch(appointment_path + "/status", headers=owner, json={"status": "confirmed"})
    assert confirmed.status_code == 200, confirmed.text
    task = client.post("/api/transport-tasks/", headers=owner, json={
        "appointment_id": appointment_id, "staff_id": staff_id, "vehicle_id": vehicle.json()["id"],
    })
    assert task.status_code == 201, task.text
    task_path = f"/api/transport-tasks/{task.json()['id']}"
    # Açık görev varken kaynak değiştirilemez; kaynağa erişen eski token da sınanır.
    assert client.patch(f"/api/vendor-staff/{staff_id}/roles/{role_id}/revoke", headers=owner).status_code == 409
    for status in ("in_progress", "completed"):
        updated = client.patch(task_path + "/status", headers=courier, json={"status": status})
        assert updated.status_code == 200, updated.text
    completed = client.get(appointment_path, headers=customer)
    assert completed.status_code == 200, completed.text
    assert completed.json()["status"] == "completed"
    assert completed.json()["confirmed_by"] == data["owner"]
    assert client.patch(appointment_path + "/status", headers=customer,
                        json={"status": "cancelled"}).status_code == 409
    history = client.get(task_path + "/history", headers=courier)
    assert history.status_code == 200, history.text
    assert [(row["old_status"], row["new_status"]) for row in history.json()] == [
        (None, "assigned"), ("assigned", "in_progress"), ("in_progress", "completed"),
    ]
    assert client.get(task_path + "/history", headers=owner).json() == history.json()
    assert client.get(task_path + "/history", headers=customer).status_code == 403
    revoked = client.patch(f"/api/vendor-staff/{staff_id}/roles/{role_id}/revoke", headers=owner)
    assert revoked.status_code == 200, revoked.text
    assert client.get(task_path + "/history", headers=courier).status_code == 404
    assert client.get(appointment_path, headers=customer).json()["status"] == "completed"
    with pg_sessions() as session:
        appointment = session.get(Appointment, appointment_id)
        assert session.get(Order, appointment.order_id).status == "pickup_scheduled"
