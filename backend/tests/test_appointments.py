from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.models.appointment import Appointment
from app.models.order import Order
from app.models.order_address import OrderAddress
from app.models.role import Role
from app.models.transport_task import TransportTask
from app.models.user import User
from app.models.vendor import Vendor
from app.models.vendor_staff import VendorStaff
from app.models.vendor_time_slot import VendorTimeSlot
from test_security_integration import env  # noqa: F401
from test_transport_tasks import headers, logistics  # noqa: F401


@pytest.fixture()
def appointments(logistics):
    client, sessions = logistics
    with sessions() as session:
        customer_role = session.scalar(select(Role).where(Role.code == "customer"))
        customer = session.get(User, 7)
        customer.roles.append(customer_role)
        session.add(User(id=8, full_name="Diğer Müşteri", phone_number="5551110008", password_hash="unused", roles=[customer_role]))
        for appointment in session.scalars(select(Appointment)):
            appointment.status = "cancelled"
        for order_id in (1, 2):
            session.add(OrderAddress(
                id=order_id + 2, order_id=order_id, address_type="delivery", recipient_name="Teslimat Müşterisi",
                recipient_phone="5551110007", city_name="İstanbul", district_name="Kadıköy",
                neighborhood="Moda", address_line="Teslimat Sokak No 2",
            ))
        session.commit()
    return client, sessions


def request_body(**changes):
    return {"order_id": 1, "appointment_type": "pickup", "time_slot_id": 1, **changes}


def request(client, *, user_id=7, role="customer", **changes):
    return client.post("/api/appointments/", headers=headers(user_id, role), json=request_body(**changes))


def status(client, appointment_id, new_status, *, user_id=1, role="vendor_owner"):
    return client.patch(f"/api/appointments/{appointment_id}/status", headers=headers(user_id, role), json={"status": new_status})


def confirm(client):
    response = request(client)
    assert response.status_code == 201, response.text
    appointment_id = response.json()["id"]
    approved = status(client, appointment_id, "confirmed")
    assert approved.status_code == 200, approved.text
    return appointment_id


def dispatch(client, appointment_id):
    response = client.post("/api/transport-tasks/", headers=headers(1, "vendor_owner"), json={
        "appointment_id": appointment_id, "staff_id": 101, "vehicle_id": 1,
    })
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_customer_request_vendor_confirmation_and_transport_assignment(appointments):
    client, sessions = appointments
    response = request(client)
    assert response.status_code == 201, response.text
    appointment = response.json()
    assert (appointment["status"], appointment["proposal_source"], appointment["requested_by"]) == ("requested", "customer", 7)
    assert appointment["vendor_id"] == 1
    assert appointment["address_id"] == 1
    assert appointment["confirmed_by"] is None
    assert appointment["confirmed_at"] is None
    blocked = client.post("/api/transport-tasks/", headers=headers(1, "vendor_owner"), json={
        "appointment_id": appointment["id"], "staff_id": 101, "vehicle_id": 1,
    })
    assert blocked.status_code == 409
    confirmed = status(client, appointment["id"], "confirmed")
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["confirmed_by"] == 1
    assert confirmed.json()["confirmed_at"]
    dispatch(client, appointment["id"])
    with sessions() as session:
        assert session.get(Order, 1).status == "pickup_scheduled"


def test_vendor_proposal_requires_customer_not_another_vendor_employee(appointments):
    client, _ = appointments
    response = request(client, user_id=1, role="vendor_owner")
    assert response.status_code == 201, response.text
    appointment_id = response.json()["id"]
    assert response.json()["proposal_source"] == "vendor"
    assert status(client, appointment_id, "confirmed").status_code == 403
    assert status(client, appointment_id, "confirmed", user_id=6, role="operations_staff").status_code == 403
    assert status(client, appointment_id, "confirmed", user_id=7, role="customer").status_code == 200


@pytest.mark.parametrize("decision", ["confirmed", "rejected"])
def test_customer_cannot_decide_own_request(appointments, decision):
    client, _ = appointments
    appointment_id = request(client).json()["id"]
    assert status(client, appointment_id, decision, user_id=7, role="customer").status_code == 403


def test_rejection_releases_capacity_and_preserves_history(appointments):
    client, sessions = appointments
    with sessions() as session:
        session.get(VendorTimeSlot, 1).max_appointments = 1
        session.commit()
    appointment_id = request(client).json()["id"]
    assert request(client, order_id=2).status_code == 409
    assert status(client, appointment_id, "rejected").status_code == 200
    assert request(client, order_id=2).status_code == 201
    assert status(client, appointment_id, "confirmed").status_code == 409
    assert client.get(f"/api/appointments/{appointment_id}", headers=headers(7, "customer")).json()["status"] == "rejected"


def test_unauthenticated_requests_are_rejected(appointments):
    client, _ = appointments
    assert client.post("/api/appointments/", json=request_body()).status_code == 401
    assert client.get("/api/appointments/order/1").status_code == 401
    assert client.get("/api/vendor-time-slots/vendor/1").status_code == 401


@pytest.mark.parametrize("user_id,role", [(8, "customer"), (2, "vendor_owner"), (3, "courier"), (4, "courier")])
def test_unrelated_customers_vendors_and_couriers_cannot_access(appointments, user_id, role):
    client, _ = appointments
    appointment_id = request(client).json()["id"]
    token = headers(user_id, role)
    assert request(client, user_id=user_id, role=role).status_code == 404
    assert client.get(f"/api/appointments/{appointment_id}", headers=token).status_code == 404
    assert client.get("/api/appointments/order/1", headers=token).status_code == 404
    assert status(client, appointment_id, "confirmed", user_id=user_id, role=role).status_code == 404
    assert client.post(f"/api/appointments/{appointment_id}/reschedule", headers=token, json={"time_slot_id": 2}).status_code == 404


def test_vendor_listing_and_customer_order_history(appointments):
    client, _ = appointments
    appointment_id = request(client).json()["id"]
    response = client.get("/api/appointments/vendor/1?status=requested", headers=headers(6, "operations_staff"))
    assert response.status_code == 200
    assert [row["id"] for row in response.json()] == [appointment_id]
    assert client.get("/api/appointments/vendor/1", headers=headers(7, "customer")).status_code == 403
    history = client.get("/api/appointments/order/1", headers=headers(7, "customer")).json()
    assert {row["status"] for row in history} == {"cancelled", "requested"}
    assert len(client.get("/api/appointments/order/1?limit=1", headers=headers(7, "customer")).json()) == 1


@pytest.mark.parametrize("changes", [
    {"requested_by": 1}, {"vendor_id": 2}, {"proposal_source": "vendor"},
    {"status": "confirmed"}, {"confirmed_by": 1}, {"address_id": 0}, {"time_slot_id": -1},
])
def test_protected_appointment_fields_and_bad_ids_are_rejected(appointments, changes):
    client, _ = appointments
    assert request(client, **changes).status_code == 422


@pytest.mark.parametrize("target", ["slot_vendor", "slot_type", "address_other_order", "address_type", "missing_address"])
def test_slot_and_address_must_match_order_vendor_and_type(appointments, target):
    client, sessions = appointments
    changes = {}
    with sessions() as session:
        if target == "slot_vendor":
            session.get(VendorTimeSlot, 1).vendor_id = 2
        elif target == "slot_type":
            session.get(VendorTimeSlot, 1).slot_type = "delivery"
        elif target == "address_other_order":
            changes["address_id"] = 2
        elif target == "address_type":
            changes["address_id"] = 3
        else:
            changes["address_id"] = 99999
        session.commit()
    assert request(client, **changes).status_code == 409


@pytest.mark.parametrize("target", ["inactive_slot", "past_slot", "full_slot", "vendor_suspended", "inactive_user", "revoked_staff"])
def test_current_database_state_is_used_at_booking(appointments, target):
    client, sessions = appointments
    with sessions() as session:
        if target == "inactive_slot":
            session.get(VendorTimeSlot, 1).is_active = False
        elif target == "past_slot":
            session.get(VendorTimeSlot, 1).starts_at = datetime.now(timezone.utc) - timedelta(hours=1)
        elif target == "full_slot":
            session.get(VendorTimeSlot, 1).max_appointments = 1
        elif target == "vendor_suspended":
            session.get(Vendor, 1).status = "suspended"
        elif target == "inactive_user":
            session.get(User, 7).is_active = False
        else:
            session.get(VendorStaff, 104).is_active = False
        session.commit()
    if target == "full_slot":
        assert request(client, order_id=2).status_code == 201
    response = request(client, user_id=6, role="operations_staff") if target == "revoked_staff" else request(client)
    assert response.status_code == {"vendor_suspended": 404, "inactive_user": 403, "revoked_staff": 404}.get(target, 409)


def test_duplicate_request_is_rejected_even_in_another_slot(appointments):
    client, _ = appointments
    assert request(client).status_code == 201
    assert request(client, time_slot_id=2).status_code == 409


@pytest.mark.parametrize("kind,order_status,allowed", [
    ("pickup", "under_inspection", False), ("pickup", "cancelled", False),
    ("delivery", "ready_for_delivery", True), ("delivery", "washing", False),
    ("delivery", "out_for_delivery", False),
    ("return", "price_rejected", True), ("return", "return_scheduled", True),
    ("return", "washing", False), ("return", "returning", False),
])
def test_booking_types_are_limited_to_correct_order_stage(appointments, kind, order_status, allowed):
    client, sessions = appointments
    with sessions() as session:
        session.get(Order, 1).status = order_status
        session.get(VendorTimeSlot, 1).slot_type = kind
        session.commit()
    response = request(client, appointment_type=kind)
    assert response.status_code == (201 if allowed else 409), response.text
    if allowed and kind == "return":
        with sessions() as session:
            address = session.get(OrderAddress, response.json()["address_id"])
            assert address.address_type == "return"
            assert address.address_line == session.get(OrderAddress, 3).address_line
            assert address.id != 3


def test_confirmation_rechecks_slot_and_order(appointments):
    client, sessions = appointments
    appointment_id = request(client).json()["id"]
    with sessions() as session:
        session.get(VendorTimeSlot, 1).is_active = False
        session.commit()
    assert status(client, appointment_id, "confirmed").status_code == 409
    assert status(client, appointment_id, "rejected").status_code == 200


def test_cancel_assigned_transport_and_keep_confirmation_history(appointments):
    client, sessions = appointments
    appointment_id = confirm(client)
    task_id = dispatch(client, appointment_id)
    cancelled = status(client, appointment_id, "cancelled", user_id=7, role="customer")
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["confirmed_by"] == 1
    assert cancelled.json()["confirmed_at"]
    with sessions() as session:
        assert session.get(TransportTask, task_id).status == "cancelled"
        assert session.get(Order, 1).status == "pickup_scheduled"
    assert request(client).status_code == 201


@pytest.mark.parametrize("task_status", ["in_progress", "completed"])
def test_cannot_cancel_or_reschedule_started_transport(appointments, task_status):
    client, sessions = appointments
    appointment_id = confirm(client)
    task_id = dispatch(client, appointment_id)
    with sessions() as session:
        session.get(TransportTask, task_id).status = task_status
        session.commit()
    assert status(client, appointment_id, "cancelled").status_code == 409
    assert client.post(f"/api/appointments/{appointment_id}/reschedule", headers=headers(1, "vendor_owner"), json={"time_slot_id": 2}).status_code == 409
    with sessions() as session:
        assert session.get(Appointment, appointment_id).status == "confirmed"
        assert session.get(TransportTask, task_id).status == task_status


def test_atomic_alternative_slot_requires_new_customer_confirmation(appointments):
    client, sessions = appointments
    old_id = confirm(client)
    task_id = dispatch(client, old_id)
    response = client.post(f"/api/appointments/{old_id}/reschedule", headers=headers(1, "vendor_owner"), json={"time_slot_id": 2, "notes": "Alternatif saat"})
    assert response.status_code == 201, response.text
    new = response.json()
    assert new["id"] != old_id
    assert (new["status"], new["proposal_source"], new["requested_by"]) == ("requested", "vendor", 1)
    assert new["confirmed_at"] is None
    assert new["notes"] == "Alternatif saat"
    with sessions() as session:
        old = session.get(Appointment, old_id)
        assert old.status == "cancelled"
        assert old.time_slot_id == 1
        assert old.confirmed_by == 1
        assert session.get(TransportTask, task_id).status == "cancelled"
    assert status(client, new["id"], "confirmed").status_code == 403
    assert status(client, new["id"], "confirmed", user_id=7, role="customer").status_code == 200
    dispatch(client, new["id"])


def test_failed_reschedule_rolls_back_appointment_and_transport(appointments):
    client, sessions = appointments
    old_id = confirm(client)
    task_id = dispatch(client, old_id)
    with sessions() as session:
        session.get(VendorTimeSlot, 2).max_appointments = 1
        session.commit()
    assert request(client, order_id=2, time_slot_id=2).status_code == 201
    response = client.post(f"/api/appointments/{old_id}/reschedule", headers=headers(1, "vendor_owner"), json={"time_slot_id": 2})
    assert response.status_code == 409
    with sessions() as session:
        assert session.get(Appointment, old_id).status == "confirmed"
        assert session.get(TransportTask, task_id).status == "assigned"
        assert len(session.scalars(select(Appointment).where(Appointment.order_id == 1)).all()) == 2


def slot_body(**changes):
    now = datetime.now(timezone.utc) + timedelta(days=2)
    return {"slot_type": "pickup", "starts_at": now.isoformat(), "ends_at": (now + timedelta(hours=1)).isoformat(), "max_appointments": 2, **changes}


def test_slot_creation_capacity_and_active_management(appointments):
    client, _ = appointments
    token = headers(6, "operations_staff")
    response = client.post("/api/vendor-time-slots/vendor/1", headers=token, json=slot_body(notes="İç operasyon notu"))
    assert response.status_code == 201, response.text
    slot_id = response.json()["id"]
    listing = client.get("/api/vendor-time-slots/vendor/1?slot_type=pickup", headers=headers(7, "customer")).json()
    assert any(row["id"] == slot_id and row["remaining_capacity"] == 2 for row in listing)
    assert all("notes" not in row for row in listing)
    updated = client.patch(f"/api/vendor-time-slots/{slot_id}", headers=token, json={"max_appointments": 3, "is_active": False})
    assert updated.status_code == 200
    assert updated.json()["max_appointments"] == 3
    assert slot_id not in {row["id"] for row in client.get("/api/vendor-time-slots/vendor/1", headers=headers(7, "customer")).json()}
    managed = client.get("/api/vendor-time-slots/vendor/1?include_unavailable=true", headers=token)
    assert slot_id in {row["id"] for row in managed.json()}


def test_slot_capacity_cannot_fall_below_bookings(appointments):
    client, _ = appointments
    assert request(client).status_code == 201
    assert request(client, order_id=2).status_code == 201
    token = headers(1, "vendor_owner")
    assert client.patch("/api/vendor-time-slots/1", headers=token, json={"max_appointments": 1}).status_code == 409
    assert client.patch("/api/vendor-time-slots/1", headers=token, json={"max_appointments": 2}).status_code == 200
    slots = client.get("/api/vendor-time-slots/vendor/1", headers=headers(7, "customer")).json()
    assert 1 not in {row["id"] for row in slots}


@pytest.mark.parametrize("user_id,role", [(7, "customer"), (2, "vendor_owner"), (3, "courier")])
def test_slot_writes_and_private_listing_require_active_vendor_manager(appointments, user_id, role):
    client, _ = appointments
    token = headers(user_id, role)
    assert client.post("/api/vendor-time-slots/vendor/1", headers=token, json=slot_body()).status_code == 403
    assert client.patch("/api/vendor-time-slots/1", headers=token, json={"is_active": False}).status_code == 403
    assert client.get("/api/vendor-time-slots/vendor/1?include_unavailable=true", headers=token).status_code == 403


@pytest.mark.parametrize("changes", [
    {"starts_at": "2030-01-01T10:00:00"}, {"ends_at": "2030-01-01T10:00:00"},
    {"max_appointments": 0}, {"vendor_id": 2}, {"slot_type": "invalid"},
])
def test_slot_schema_validates_dates_capacity_and_protected_fields(appointments, changes):
    client, _ = appointments
    assert client.post("/api/vendor-time-slots/vendor/1", headers=headers(1, "vendor_owner"), json=slot_body(**changes)).status_code == 422


@pytest.mark.parametrize("changes", [{}, {"is_active": None}, {"max_appointments": None}, {"starts_at": "2030-01-01T10:00:00Z"}, {"max_appointments": -1}])
def test_slot_patch_cannot_move_window_or_null_capacity(appointments, changes):
    client, _ = appointments
    assert client.patch("/api/vendor-time-slots/1", headers=headers(1, "vendor_owner"), json=changes).status_code == 422


def test_invalid_transitions_and_same_slot_reschedule(appointments):
    client, _ = appointments
    appointment_id = confirm(client)
    assert status(client, appointment_id, "rejected").status_code == 409
    assert status(client, appointment_id, "completed").status_code == 422
    assert client.post(f"/api/appointments/{appointment_id}/reschedule", headers=headers(1, "vendor_owner"), json={"time_slot_id": 1}).status_code == 409
    assert status(client, appointment_id, "cancelled").status_code == 200
    assert status(client, appointment_id, "confirmed").status_code == 409
