from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from app.auth.jwt import create_access_token
from app.models.appointment import Appointment
from app.models.order import Order
from app.models.order_address import OrderAddress
from app.models.transport_task import TransportTask, TransportTaskStatusHistory
from app.services.transport_task_service import TransportTaskService
from app.models.user import User
from app.models.vehicle import Vehicle
from app.models.vendor import Vendor
from app.models.vendor_staff import VendorStaff, VendorStaffRole
from app.models.vendor_time_slot import VendorTimeSlot
from test_security_integration import env  # noqa: F401


def headers(user_id, role):
    return {"Authorization": "Bearer " + create_access_token({"user_id": user_id, "roles": [role]})}


@pytest.fixture()
def logistics(env):
    client, sessions = env
    now = datetime.now(timezone.utc)
    with sessions() as session:
        session.add_all([
            User(id=i, full_name=f"Kişi {i}", phone_number=f"555111{i:04d}", password_hash="unused")
            for i in range(1, 8)
        ])
        session.flush()
        session.add_all([
            Vendor(id=1, owner_user_id=1, company_name="A Firma", phone_number="5551110001", status="approved"),
            Vendor(id=2, owner_user_id=2, company_name="B Firma", phone_number="5551110002", status="approved"),
        ])
        session.flush()
        session.add_all([
            VendorStaff(id=101, vendor_id=1, user_id=3, joined_at=now - timedelta(days=1)),
            VendorStaff(id=102, vendor_id=2, user_id=4, joined_at=now - timedelta(days=1)),
            VendorStaff(id=103, vendor_id=1, user_id=5, joined_at=now - timedelta(days=1)),
            VendorStaff(id=104, vendor_id=1, user_id=6, joined_at=now - timedelta(days=1)),
            Vehicle(id=1, vendor_id=1, license_plate="34AAA101"),
            Vehicle(id=2, vendor_id=2, license_plate="34BBB101"),
            Vehicle(id=3, vendor_id=1, license_plate="34AAA102"),
            Order(id=1, order_number="SIP-A", customer_id=7, vendor_id=1, status="pickup_scheduled"),
            Order(id=2, order_number="SIP-B", customer_id=7, vendor_id=1, status="pickup_scheduled"),
        ])
        session.flush()
        session.add_all([
            VendorStaffRole(staff_id=staff_id, role_code=role, assigned_by=owner)
            for staff_id, role, owner in [
                (101, "courier", 1), (102, "courier", 2),
                (103, "courier", 1), (104, "operations_staff", 1),
            ]
        ])
        for i in (1, 2):
            session.add(VendorTimeSlot(
                id=i, vendor_id=1, slot_type="pickup", starts_at=now + timedelta(days=1, minutes=15 * i),
                ends_at=now + timedelta(days=1, hours=1, minutes=15 * i), max_appointments=5,
            ))
            session.add(OrderAddress(
                id=i, order_id=i, address_type="pickup", recipient_name="Müşteri",
                recipient_phone="5551110007", city_name="İstanbul", district_name="Kadıköy",
                neighborhood="Moda", address_line="Örnek Sokak No 1",
            ))
        session.flush()
        for i in (1, 2):
            session.add(Appointment(
                id=i, order_id=i, vendor_id=1, time_slot_id=i, address_id=i,
                appointment_type="pickup", requested_by=7, confirmed_by=1,
                confirmed_at=now, status="confirmed",
            ))
        session.commit()
    return client, sessions


def body(**changes):
    return {"appointment_id": 1, "staff_id": 101, "vehicle_id": 1, **changes}


def create(client, **changes):
    return client.post("/api/transport-tasks/", headers=headers(1, "vendor_owner"), json=body(**changes))


def test_courier_completion_finishes_appointment_and_preserves_order(logistics):
    client, sessions = logistics
    response = create(client, notes="Kapıdan alım")
    assert response.status_code == 201, response.text
    task = response.json()
    assert task["vendor_id"] == 1
    assert task["assigned_by"] == 1
    assert task["staff_id"] == 101  # vendor_staff.id; kurye users.id=3
    assert task["assigned_at"]
    for status in ("in_progress", "completed"):
        response = client.patch(
            f"/api/transport-tasks/{task['id']}/status", headers=headers(3, "courier"), json={"status": status}
        )
        assert response.status_code == 200, response.text
        assert response.json()["status"] == status
    with sessions() as session:
        assert session.get(Order, 1).status == "pickup_scheduled"
        assert session.get(Appointment, 1).status == "completed"
    assert create(client).status_code == 409  # Tamamlanan görevin geçmişi korunur.


def test_authentication_and_platform_role(logistics):
    client, _ = logistics
    assert client.post("/api/transport-tasks/", json=body()).status_code == 401
    assert client.post("/api/transport-tasks/", headers=headers(7, "customer"), json=body()).status_code == 403
    assert client.post("/api/transport-tasks/", headers=headers(3, "courier"), json=body()).status_code == 403
    for path in ("/api/transport-tasks/1", "/api/transport-tasks/vendor/1", "/api/transport-tasks/vendor/1/assignment-options"):
        assert client.get(path).status_code == 401


def test_other_vendor_and_unrelated_courier_cannot_read_or_change_task(logistics):
    client, _ = logistics
    task_id = create(client).json()["id"]
    assert client.post("/api/transport-tasks/", headers=headers(2, "vendor_owner"), json=body()).status_code == 403
    for user_id, role in [(2, "vendor_owner"), (4, "courier"), (5, "courier")]:
        token = headers(user_id, role)
        assert client.get(f"/api/transport-tasks/{task_id}", headers=token).status_code == 404
        assert client.patch(f"/api/transport-tasks/{task_id}/status", headers=token, json={"status": "in_progress"}).status_code == 404
    assert client.get("/api/transport-tasks/vendor/1", headers=headers(5, "courier")).json() == []
    assert len(client.get("/api/transport-tasks/vendor/1", headers=headers(3, "courier")).json()) == 1
    assert client.get("/api/transport-tasks/vendor/1", headers=headers(2, "vendor_owner")).status_code == 403


@pytest.mark.parametrize("changes", [{"staff_id": 102}, {"staff_id": 3}, {"staff_id": 104}, {"vehicle_id": 2}])
def test_assignment_rejects_wrong_vendor_user_id_and_non_courier(logistics, changes):
    client, sessions = logistics
    assert create(client, **changes).status_code == 409
    with sessions() as session:
        assert session.scalar(select(TransportTask.id)) is None


@pytest.mark.parametrize("target", ["staff", "future_staff", "revoked_role", "user", "vehicle", "deleted_vehicle", "vendor"])
def test_assignment_uses_current_database_membership_and_resource_state(logistics, target):
    client, sessions = logistics
    with sessions() as session:
        if target == "staff":
            session.get(VendorStaff, 101).is_active = False
        elif target == "future_staff":
            session.get(VendorStaff, 101).joined_at = datetime.now(timezone.utc) + timedelta(days=3)
        elif target == "revoked_role":
            role = session.scalar(select(VendorStaffRole).where(VendorStaffRole.staff_id == 101))
            role.revoked_at = datetime.now(timezone.utc)
            role.revoked_by = 1
        elif target == "user":
            session.get(User, 3).is_active = False
        elif target == "vehicle":
            session.get(Vehicle, 1).status = "maintenance"
        elif target == "deleted_vehicle":
            vehicle = session.get(Vehicle, 1)
            vehicle.status = "inactive"
            vehicle.deleted_at = datetime.now(timezone.utc)
        else:
            session.get(Vendor, 1).status = "suspended"
        session.commit()
    assert create(client).status_code == (403 if target == "vendor" else 409)


@pytest.mark.parametrize("status", ["requested", "cancelled", "completed", "rejected"])
def test_unconfirmed_and_closed_appointments_cannot_be_assigned(logistics, status):
    client, sessions = logistics
    with sessions() as session:
        session.get(Appointment, 1).status = status
        session.commit()
    assert create(client).status_code == 409


def test_duplicate_cancel_and_reassign_preserve_history(logistics):
    client, sessions = logistics
    task_id = create(client).json()["id"]
    assert create(client).status_code == 409
    assert client.patch(f"/api/transport-tasks/{task_id}/status", headers=headers(3, "courier"), json={"status": "cancelled"}).status_code == 403
    assert client.patch(f"/api/transport-tasks/{task_id}/status", headers=headers(1, "vendor_owner"), json={"status": "cancelled"}).status_code == 200
    response = create(client, staff_id=103, vehicle_id=3)
    assert response.status_code == 201, response.text
    assert response.json()["id"] != task_id
    with sessions() as session:
        assert session.get(TransportTask, task_id).status == "cancelled"


@pytest.mark.parametrize("changes", [{"staff_id": 103}, {"vehicle_id": 3}, {}])
def test_overlapping_assignment_rejects_busy_staff_or_vehicle(logistics, changes):
    client, _ = logistics
    assert create(client).status_code == 201
    assert create(client, appointment_id=2, **changes).status_code == 409
    # Bağımsız personel ve araç aynı zaman aralığında çalışabilir.
    assert create(client, appointment_id=2, staff_id=103, vehicle_id=3).status_code == 201


def test_adjacent_slots_can_reuse_staff_and_vehicle(logistics):
    client, sessions = logistics
    with sessions() as session:
        first = session.get(VendorTimeSlot, 1)
        second = session.get(VendorTimeSlot, 2)
        second.starts_at = first.ends_at
        second.ends_at = first.ends_at + timedelta(hours=1)
        session.commit()
    assert create(client).status_code == 201
    assert create(client, appointment_id=2).status_code == 201


def test_assignment_options_and_operations_staff_permissions(logistics):
    client, _ = logistics
    token = headers(6, "operations_staff")
    response = client.get("/api/transport-tasks/vendor/1/assignment-options", headers=token)
    assert response.status_code == 200
    assert {s["staff_id"] for s in response.json()["staff"]} == {101, 103}
    assert {v["vehicle_id"] for v in response.json()["vehicles"]} == {1, 3}
    assert client.post("/api/transport-tasks/", headers=token, json=body()).status_code == 201
    assert client.get("/api/transport-tasks/vendor/1/assignment-options", headers=headers(3, "courier")).status_code == 403


def test_invalid_status_and_injected_assignment_fields_are_rejected(logistics):
    client, _ = logistics
    for changes in ({"assigned_by": 2}, {"vendor_id": 2}, {"status": "completed"}, {"staff_id": 0}):
        assert create(client, **changes).status_code == 422
    task_id = create(client).json()["id"]
    token = headers(1, "vendor_owner")
    assert client.patch(f"/api/transport-tasks/{task_id}/status", headers=token, json={"status": "completed"}).status_code == 409
    assert client.patch(f"/api/transport-tasks/{task_id}/status", headers=token, json={"status": "assigned"}).status_code == 422
    assert client.patch(f"/api/transport-tasks/{task_id}/status", headers=token, json={"status": "cancelled"}).status_code == 200
    assert client.patch(f"/api/transport-tasks/{task_id}/status", headers=token, json={"status": "in_progress"}).status_code == 409


@pytest.mark.parametrize("order_status", ["cancelled", "under_inspection", "awaiting_payment", "washing"])
def test_inappropriate_order_stage_cannot_start_pickup(logistics, order_status):
    client, sessions = logistics
    with sessions() as session:
        session.get(Order, 1).status = order_status
        session.commit()
    assert create(client).status_code == 409


def test_revoked_courier_loses_access_even_with_existing_token(logistics):
    client, sessions = logistics
    task_id = create(client).json()["id"]
    with sessions() as session:
        session.get(VendorStaff, 101).is_active = False
        session.commit()
    token = headers(3, "courier")
    assert client.get(f"/api/transport-tasks/{task_id}", headers=token).status_code == 404
    assert client.patch(f"/api/transport-tasks/{task_id}/status", headers=token, json={"status": "in_progress"}).status_code == 404
    assert client.get("/api/transport-tasks/vendor/1", headers=token).status_code == 403


@pytest.mark.parametrize("appointment_type,order_status,allowed", [
    ("delivery", "ready_for_delivery", True),
    ("delivery", "out_for_delivery", True),
    ("delivery", "washing", False),
    ("delivery", "awaiting_payment", False),
    ("return", "price_rejected", True),
    ("return", "return_scheduled", True),
    ("return", "returning", True),
    ("return", "washing", False),
    ("return", "delivered", False),
])
def test_delivery_and_revision_return_follow_separate_order_stages(logistics, appointment_type, order_status, allowed):
    client, sessions = logistics
    with sessions() as session:
        session.get(Appointment, 1).appointment_type = appointment_type
        session.get(OrderAddress, 1).address_type = appointment_type
        session.get(VendorTimeSlot, 1).slot_type = appointment_type
        session.get(Order, 1).status = order_status
        session.commit()
    assert create(client).status_code == (201 if allowed else 409)


@pytest.mark.parametrize("target", ["courier", "vehicle", "appointment", "order"])
def test_task_cannot_start_if_resources_or_appointment_become_unavailable(logistics, target):
    client, sessions = logistics
    task_id = create(client).json()["id"]
    with sessions() as session:
        if target == "courier":
            session.get(VendorStaff, 101).is_active = False
        elif target == "vehicle":
            session.get(Vehicle, 1).status = "maintenance"
        elif target == "appointment":
            session.get(Appointment, 1).status = "cancelled"
        else:
            session.get(Order, 1).status = "cancelled"
        session.commit()
    token = headers(1, "vendor_owner")
    assert client.patch(f"/api/transport-tasks/{task_id}/status", headers=token, json={"status": "in_progress"}).status_code == 409
    # Geçersiz hale gelen görev yine de iptal edilip geçmişte tutulabilir.
    assert client.patch(f"/api/transport-tasks/{task_id}/status", headers=token, json={"status": "cancelled"}).status_code == 200


def test_stale_operations_token_cannot_dispatch_after_membership_is_removed(logistics):
    client, sessions = logistics
    with sessions() as session:
        session.get(VendorStaff, 104).is_active = False
        session.commit()
    assert client.post("/api/transport-tasks/", headers=headers(6, "operations_staff"), json=body()).status_code == 403


def test_history_is_ordered_paginated_and_read_only(logistics):
    client, sessions = logistics
    task_id = create(client).json()["id"]
    other_task_id = create(client, appointment_id=2, staff_id=103, vehicle_id=3).json()["id"]
    # SQLite SQL 43 tetikleyicisini çalıştırmaz; okuma/yetki testi için kayıt ekle.
    with sessions() as session:
        session.add_all([
            TransportTaskStatusHistory(task_id=task_id, old_status=None, new_status="assigned"),
            TransportTaskStatusHistory(task_id=other_task_id, old_status=None, new_status="assigned"),
            TransportTaskStatusHistory(task_id=task_id, old_status="assigned", new_status="in_progress"),
        ])
        session.commit()
    path = f"/api/transport-tasks/{task_id}/history"
    token = headers(3, "courier")
    response = client.get(path, headers=token)
    assert response.status_code == 200
    rows = response.json()
    assert [row["new_status"] for row in rows] == ["assigned", "in_progress"]
    assert all(row["task_id"] == task_id and row["changed_at"] for row in rows)
    assert client.get(path + "?offset=1&limit=1", headers=token).json() == rows[1:]
    assert client.get(path + "?offset=20", headers=token).json() == []
    for query in ("offset=-1", "limit=0", "limit=201"):
        assert client.get(path + "?" + query, headers=token).status_code == 422
    for method in (client.post, client.patch, client.delete):
        assert method(path, headers=token).status_code == 405


def test_history_uses_current_task_access_and_hides_unrelated_tasks(logistics):
    client, sessions = logistics
    task_id = create(client).json()["id"]
    path = f"/api/transport-tasks/{task_id}/history"
    assert client.get(path).status_code == 401
    assert client.get(path, headers=headers(7, "customer")).status_code == 403
    for user_id, role in [(2, "vendor_owner"), (4, "courier"), (5, "courier")]:
        assert client.get(path, headers=headers(user_id, role)).status_code == 404
    assert client.get(path, headers=headers(1, "vendor_owner")).json() == []
    assert client.get("/api/transport-tasks/99999/history", headers=headers(1, "vendor_owner")).status_code == 404
    with sessions() as session:
        session.get(VendorStaff, 101).is_active = False
        session.commit()
    assert client.get(path, headers=headers(3, "courier")).status_code == 404


@pytest.mark.parametrize("sqlstate", ["P0001", "40001", "40P01", "08006"])
def test_known_database_conflicts_return_409_and_unknown_errors_propagate(logistics, monkeypatch, sqlstate):
    client, _ = logistics
    task_id = create(client).json()["id"]

    class DatabaseFailure(Exception):
        pass

    failure = DatabaseFailure("internal database detail")
    failure.sqlstate = sqlstate

    def fail(*args, **kwargs):
        raise DBAPIError("UPDATE", {}, failure)

    monkeypatch.setattr(TransportTaskService, "update_status", fail)
    call = lambda: client.patch(
        f"/api/transport-tasks/{task_id}/status", headers=headers(3, "courier"),
        json={"status": "in_progress"},
    )
    if sqlstate == "08006":
        with pytest.raises(DBAPIError):
            call()
    else:
        response = call()
        assert response.status_code == 409
        assert "internal database detail" not in response.text
