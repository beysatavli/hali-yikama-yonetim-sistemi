from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.database import get_db
from app.main import app
from app.models.appointment import Appointment
from app.models.order import Order
from app.models.order_address import OrderAddress
from app.models.transport_task import TransportTask
from app.models.vendor_time_slot import VendorTimeSlot
from app.services.appointment_service import AppointmentService
from app.services.time_slot_service import OCCUPYING_STATUSES, TimeSlotService
from app.services.transport_task_service import TransportTaskService
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


@pytest.fixture()
def pg_booking(pg_sessions, pg_logistics):
    data = dict(pg_logistics)
    with pg_sessions() as session:
        old = [session.get(Appointment, item) for item in data["appointments"]]
        data["orders"] = [item.order_id for item in old]
        data["slot"] = old[0].time_slot_id
        data["customer"] = session.get(Order, data["orders"][0]).customer_id
        for appointment in old:
            appointment.status = "cancelled"
        session.commit()
    return data


@pytest.fixture()
def pg_client(pg_sessions):
    def override_db():
        with pg_sessions() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)


def booking_data(data, index=0, **changes):
    return {"order_id": data["orders"][index], "appointment_type": "pickup", "time_slot_id": data["slot"], **changes}


def new_slot(pg_sessions, data, *, kind="pickup", capacity=2):
    start = datetime.now(timezone.utc) + timedelta(days=2)
    with pg_sessions() as session:
        slot = TimeSlotService.create_slot(session, data["owner"], data["vendor"], {
            "slot_type": kind, "starts_at": start, "ends_at": start + timedelta(hours=1), "max_appointments": capacity,
        })
        return slot.id


def make_confirmed_task(pg_sessions, data):
    with pg_sessions() as session:
        appointment = AppointmentService.create_appointment(session, data["customer"], booking_data(data))
        AppointmentService.update_status(session, data["owner"], appointment.id, "confirmed")
        task = TransportTaskService.create_task(session, data["owner"], {
            "appointment_id": appointment.id, "staff_id": data["staff"], "vehicle_id": data["vehicle"],
        })
        return appointment.id, task.id


def race(pg_sessions, operations):
    barrier = Barrier(len(operations))

    def run(operation):
        with pg_sessions() as session:
            # Gerçek kilit sırasını test et; olası deadlock testleri asılı bırakmasın.
            session.connection().exec_driver_sql("SET LOCAL lock_timeout = '5s'")
            barrier.wait(timeout=10)
            try:
                operation(session)
                return "ok"
            except ValueError:
                session.rollback()
                return "conflict"

    with ThreadPoolExecutor(max_workers=len(operations)) as pool:
        futures = [pool.submit(run, operation) for operation in operations]
        return sorted(future.result(timeout=20) for future in futures)


def test_real_api_slot_request_confirmation_and_sql38_transport(pg_sessions, pg_booking, pg_client):
    data, client = pg_booking, pg_client
    owner = headers(data["owner"], "vendor_owner")
    customer = headers(data["customer"], "customer")
    start = (datetime.now(timezone.utc) + timedelta(days=3)).astimezone(timezone(timedelta(hours=3)))
    response = client.post(f"/api/vendor-time-slots/vendor/{data['vendor']}", headers=owner, json={
        "slot_type": "pickup", "starts_at": start.isoformat(), "ends_at": (start + timedelta(hours=1)).isoformat(),
        "max_appointments": 1,
    })
    assert response.status_code == 201, response.text
    slot_id = response.json()["id"]
    assert datetime.fromisoformat(response.json()["starts_at"]) == start
    response = client.post("/api/appointments/", headers=customer, json=booking_data(data, time_slot_id=slot_id))
    assert response.status_code == 201, response.text
    appointment_id = response.json()["id"]
    assert client.patch(f"/api/appointments/{appointment_id}/status", headers=customer, json={"status": "confirmed"}).status_code == 403
    response = client.patch(f"/api/appointments/{appointment_id}/status", headers=owner, json={"status": "confirmed"})
    assert response.status_code == 200, response.text
    assert response.json()["confirmed_by"] == data["owner"]
    assert datetime.fromisoformat(response.json()["confirmed_at"]).tzinfo is not None
    response = client.post("/api/transport-tasks/", headers=owner, json={
        "appointment_id": appointment_id, "staff_id": data["staff"], "vehicle_id": data["vehicle"],
    })
    assert response.status_code == 201, response.text
    task_id = response.json()["id"]
    assert client.patch(f"/api/appointments/{appointment_id}/status", headers=customer, json={"status": "cancelled"}).status_code == 200
    with pg_sessions() as session:
        assert session.get(TransportTask, task_id).status == "cancelled"
        assert session.get(Appointment, appointment_id).confirmed_by == data["owner"]
        assert [row.new_status for row in TransportTaskService.task_history(session, data["owner"], task_id)] == [
            "assigned", "cancelled",
        ]  # Servis iptali ve SQL 42 aynı olayı iki kez yazmamalı.
    assert client.post("/api/appointments/", headers=customer, json=booking_data(data, time_slot_id=slot_id)).status_code == 201


def test_pickup_start_notifies_only_after_an_authorized_transition(pg_sessions, pg_booking, pg_client):
    data = pg_booking
    _, task_id = make_confirmed_task(pg_sessions, data)
    path = f"/api/transport-tasks/{task_id}/status"
    courier = headers(data["courier"], "courier")
    customer = headers(data["customer"], "customer")

    def titles():
        page = pg_client.get("/api/notifications", headers=customer, params={"limit": 100})
        assert page.status_code == 200
        return [item["title"] for item in page.json()["items"] if item["order_id"] == data["orders"][0]]

    assert "Alım randevusu onaylandı" in titles()
    assert "Firma personeli adresinize geliyor" not in titles()
    assert pg_client.patch(path, headers=customer, json={"status": "in_progress"}).status_code == 403
    assert "Firma personeli adresinize geliyor" not in titles()
    assert pg_client.patch(path, headers=courier, json={"status": "in_progress"}).status_code == 200
    assert pg_client.patch(path, headers=courier, json={"status": "in_progress"}).status_code == 409
    assert titles().count("Firma personeli adresinize geliyor") == 1


def test_last_slot_capacity_race_has_one_winner(pg_sessions, pg_booking):
    data = pg_booking
    slot_id = new_slot(pg_sessions, data, capacity=1)
    results = race(pg_sessions, [
        lambda session: AppointmentService.create_appointment(session, data["customer"], booking_data(data, 0, time_slot_id=slot_id)),
        lambda session: AppointmentService.create_appointment(session, data["customer"], booking_data(data, 1, time_slot_id=slot_id)),
    ])
    assert results == ["conflict", "ok"]
    with pg_sessions() as session:
        assert session.scalar(select(func.count(Appointment.id)).where(Appointment.time_slot_id == slot_id, Appointment.status.in_(OCCUPYING_STATUSES))) == 1


def test_same_order_cannot_book_two_slots_concurrently(pg_sessions, pg_booking):
    data = pg_booking
    second_slot = new_slot(pg_sessions, data)
    assert race(pg_sessions, [
        lambda session: AppointmentService.create_appointment(session, data["customer"], booking_data(data)),
        lambda session: AppointmentService.create_appointment(session, data["customer"], booking_data(data, time_slot_id=second_slot)),
    ]) == ["conflict", "ok"]


def test_opposite_slot_reschedules_use_consistent_lock_order(pg_sessions, pg_booking):
    data = pg_booking
    second_slot = new_slot(pg_sessions, data)
    with pg_sessions() as session:
        first = AppointmentService.create_appointment(session, data["customer"], booking_data(data))
        first_id = first.id
        second = AppointmentService.create_appointment(session, data["customer"], booking_data(data, 1, time_slot_id=second_slot))
        second_id = second.id
    assert race(pg_sessions, [
        lambda session: AppointmentService.reschedule(session, data["customer"], first_id, {"time_slot_id": second_slot}),
        lambda session: AppointmentService.reschedule(session, data["customer"], second_id, {"time_slot_id": data["slot"]}),
    ]) == ["ok", "ok"]


def test_transport_start_and_appointment_cancellation_cannot_both_succeed(pg_sessions, pg_booking):
    data = pg_booking
    appointment_id, task_id = make_confirmed_task(pg_sessions, data)
    assert race(pg_sessions, [
        lambda session: AppointmentService.update_status(session, data["owner"], appointment_id, "cancelled"),
        lambda session: TransportTaskService.update_status(session, data["courier"], task_id, "in_progress"),
    ]) == ["conflict", "ok"]
    with pg_sessions() as session:
        states = (session.get(Appointment, appointment_id).status, session.get(TransportTask, task_id).status)
        assert states in {("cancelled", "cancelled"), ("confirmed", "in_progress")}


def test_capacity_reduction_and_booking_serialize(pg_sessions, pg_booking):
    data = pg_booking
    slot_id = new_slot(pg_sessions, data, capacity=2)
    with pg_sessions() as session:
        AppointmentService.create_appointment(session, data["customer"], booking_data(data, time_slot_id=slot_id))
    assert race(pg_sessions, [
        lambda session: TimeSlotService.update_slot(session, data["owner"], slot_id, {"max_appointments": 1}),
        lambda session: AppointmentService.create_appointment(session, data["customer"], booking_data(data, 1, time_slot_id=slot_id)),
    ]) == ["conflict", "ok"]
    with pg_sessions() as session:
        count = session.scalar(select(func.count(Appointment.id)).where(Appointment.time_slot_id == slot_id, Appointment.status.in_(OCCUPYING_STATUSES)))
        assert count <= session.get(VendorTimeSlot, slot_id).max_appointments


def test_failed_alternative_restores_old_appointment_and_task(pg_sessions, pg_booking, pg_client):
    data = pg_booking
    appointment_id, task_id = make_confirmed_task(pg_sessions, data)
    full_slot = new_slot(pg_sessions, data, capacity=1)
    with pg_sessions() as session:
        AppointmentService.create_appointment(session, data["customer"], booking_data(data, 1, time_slot_id=full_slot))
    response = pg_client.post(f"/api/appointments/{appointment_id}/reschedule", headers=headers(data["owner"], "vendor_owner"), json={"time_slot_id": full_slot})
    assert response.status_code == 409, response.text
    with pg_sessions() as session:
        assert session.get(Appointment, appointment_id).status == "confirmed"
        assert session.get(TransportTask, task_id).status == "assigned"


def test_alternative_keeps_old_confirmation_and_requires_other_side(pg_sessions, pg_booking, pg_client):
    data = pg_booking
    appointment_id, task_id = make_confirmed_task(pg_sessions, data)
    alternative = new_slot(pg_sessions, data)
    owner = headers(data["owner"], "vendor_owner")
    customer = headers(data["customer"], "customer")
    response = pg_client.post(f"/api/appointments/{appointment_id}/reschedule", headers=owner, json={"time_slot_id": alternative})
    assert response.status_code == 201, response.text
    replacement_id = response.json()["id"]
    assert response.json()["proposal_source"] == "vendor"
    assert response.json()["confirmed_at"] is None
    assert pg_client.patch(f"/api/appointments/{replacement_id}/status", headers=owner, json={"status": "confirmed"}).status_code == 403
    assert pg_client.patch(f"/api/appointments/{replacement_id}/status", headers=customer, json={"status": "confirmed"}).status_code == 200
    with pg_sessions() as session:
        previous = session.get(Appointment, appointment_id)
        assert previous.status == "cancelled"
        assert previous.confirmed_at is not None
        assert previous.confirmed_by == data["owner"]
        assert session.get(TransportTask, task_id).status == "cancelled"


@pytest.mark.parametrize("kind,stage", [("delivery", "ready_for_delivery"), ("return", "price_rejected")])
@pytest.mark.parametrize("pg_sessions", [53], indirect=True)
def test_real_sql_delivery_and_return_address_contract(pg_sessions, pg_booking, kind, stage):
    data = pg_booking
    slot_id = new_slot(pg_sessions, data, kind=kind)
    with pg_sessions() as session:
        order = session.get(Order, data["orders"][0])
        order.status = stage
        pickup = session.scalar(select(OrderAddress).where(OrderAddress.order_id == order.id, OrderAddress.address_type == "pickup"))
        session.add(OrderAddress(order_id=order.id, address_type="delivery", recipient_name=pickup.recipient_name,
                                 recipient_phone=pickup.recipient_phone, city_name=pickup.city_name,
                                 district_name=pickup.district_name, neighborhood=pickup.neighborhood, address_line=pickup.address_line))
        session.commit()
        appointment = AppointmentService.create_appointment(session, data["customer"], booking_data(data, appointment_type=kind, time_slot_id=slot_id))
        assert session.get(OrderAddress, appointment.address_id).address_type == kind
        AppointmentService.update_status(session, data["owner"], appointment.id, "confirmed")
        task = TransportTaskService.create_task(session, data["owner"], {
            "appointment_id": appointment.id, "staff_id": data["staff"], "vehicle_id": data["vehicle"],
        })
        assert task.status == "assigned"
