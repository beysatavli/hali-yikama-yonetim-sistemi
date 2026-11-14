from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import DBAPIError

from app.database import get_db
from app.main import app
from app.models.role import Role
from app.models.transport_task import TransportTask
from app.models.user import User
from app.models.vehicle import Vehicle
from app.models.vendor_staff import VendorStaff, VendorStaffRole
from app.services.transport_task_service import TransportTaskService
from app.services.vehicle_service import VehicleService
from app.services.vendor_staff_service import VendorStaffService
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers
from test_vendor_resources import PASSWORD, TEST_HASH


@pytest.fixture()
def pg_resources(pg_sessions, pg_logistics):
    data = dict(pg_logistics)
    with pg_sessions() as session:
        candidate = User(full_name="Yeni Personel", phone_number=uuid4().hex[:20], password_hash=TEST_HASH,
                         roles=[session.scalar(select(Role).where(Role.code == "customer"))])
        session.add(candidate)
        session.commit()
        data.update(candidate=candidate.id, phone=candidate.phone_number)
    return data


@pytest.fixture()
def pg_client(pg_sessions, monkeypatch):
    def override_db():
        with pg_sessions() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    monkeypatch.setattr("app.routes.auth.engine", pg_sessions.kw["bind"])
    monkeypatch.setattr("app.routes.users.engine", pg_sessions.kw["bind"])
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)


def task_body(data):
    return {"appointment_id": data["appointments"][0], "staff_id": data["staff"], "vehicle_id": data["vehicle"]}


def race(pg_sessions, operations):
    barrier = Barrier(2)

    def run(operation):
        with pg_sessions() as session:
            session.connection().exec_driver_sql("SET LOCAL lock_timeout = '5s'")
            barrier.wait(timeout=10)
            try:
                operation(session)
                return "ok"
            except ValueError:
                session.rollback()
                return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(run, operation) for operation in operations]
        return sorted(future.result(timeout=20) for future in futures)


def test_real_api_staff_login_vehicle_and_task_lifecycle(pg_resources, pg_sessions, pg_client):
    data, client = pg_resources, pg_client
    owner = headers(data["owner"], "vendor_owner")
    response = client.post(f"/api/vendor-staff/vendor/{data['vendor']}", headers=owner, json={
        "user_id": data["candidate"], "roles": ["courier"],
    })
    assert response.status_code == 201, response.text
    staff_id = response.json()["id"]
    role_id = response.json()["roles"][0]["id"]
    assert response.json()["roles"][0]["assigned_at"]
    login = client.post("/api/auth/login", json={"phone_number": data["phone"], "password": PASSWORD})
    assert login.status_code == 200, login.text
    assert set(login.json()["user"]["roles"]) == {"customer", "courier"}
    courier = {"Authorization": "Bearer " + login.json()["access_token"]}
    assert set(client.get("/api/users/me", headers=courier).json()["roles"]) == {"customer", "courier"}
    vehicle = client.post(f"/api/vehicles/vendor/{data['vendor']}", headers=owner, json={
        "license_plate": uuid4().hex[:12], "capacity_sqm": "100.125",
    })
    assert vehicle.status_code == 201, vehicle.text
    task = client.post("/api/transport-tasks/", headers=owner, json={
        "appointment_id": data["appointments"][0], "staff_id": staff_id, "vehicle_id": vehicle.json()["id"],
    })
    assert task.status_code == 201, task.text
    task_id = task.json()["id"]
    assert client.patch(f"/api/vendor-staff/{staff_id}/status", headers=owner, json={"status": "left"}).status_code == 409
    for status in ("in_progress", "completed"):
        response = client.patch(f"/api/transport-tasks/{task_id}/status", headers=courier, json={"status": status})
        assert response.status_code == 200, response.text
    revoked = client.patch(f"/api/vendor-staff/{staff_id}/roles/{role_id}/revoke", headers=owner)
    assert revoked.status_code == 200, revoked.text
    assert revoked.json()["revoked_by"] == data["owner"]
    assert client.get(f"/api/transport-tasks/{task_id}", headers=courier).status_code == 404
    assert client.delete(f"/api/vehicles/{vehicle.json()['id']}", headers=owner).status_code == 200
    with pg_sessions() as session:
        assert [role.code for role in session.get(User, data["candidate"]).roles] == ["customer"]
        assert session.get(TransportTask, task_id).status == "completed"


def test_duplicate_membership_and_role_races(pg_resources, pg_sessions):
    data = pg_resources
    assert race(pg_sessions, [
        lambda session: VendorStaffService.add_member(session, data["owner"], data["vendor"], {"user_id": data["candidate"], "roles": ["courier"]}),
        lambda session: VendorStaffService.add_member(session, data["owner"], data["vendor"], {"user_id": data["candidate"], "roles": ["courier"]}),
    ]) == ["conflict", "ok"]
    assert race(pg_sessions, [
        lambda session: VendorStaffService.assign_role(session, data["owner"], data["staff"], "quality_control"),
        lambda session: VendorStaffService.assign_role(session, data["owner"], data["staff"], "quality_control"),
    ]) == ["conflict", "ok"]
    with pg_sessions() as session:
        assert session.scalar(select(func.count(VendorStaff.id)).where(VendorStaff.vendor_id == data["vendor"], VendorStaff.user_id == data["candidate"])) == 1


@pytest.mark.parametrize("change", ["staff_inactive", "revoke_courier", "vehicle_maintenance", "vehicle_archive"])
def test_resource_change_and_task_assignment_serialize(pg_resources, pg_sessions, change):
    data = pg_resources
    with pg_sessions() as session:
        role_id = session.scalar(select(VendorStaffRole.id).where(VendorStaffRole.staff_id == data["staff"], VendorStaffRole.role_code == "courier"))

    def change_resource(session):
        if change == "staff_inactive":
            VendorStaffService.update_status(session, data["owner"], data["staff"], "inactive")
        elif change == "revoke_courier":
            VendorStaffService.revoke_role(session, data["owner"], data["staff"], role_id)
        elif change == "vehicle_archive":
            VehicleService.archive_vehicle(session, data["owner"], data["vehicle"])
        else:
            VehicleService.update_vehicle(session, data["owner"], data["vehicle"], {"status": "maintenance"})

    assert race(pg_sessions, [
        change_resource,
        lambda session: TransportTaskService.create_task(session, data["owner"], task_body(data)),
    ]) == ["conflict", "ok"]
    with pg_sessions() as session:
        task = session.scalar(select(TransportTask).where(TransportTask.vendor_id == data["vendor"]))
        if task is not None:
            assert session.get(VendorStaff, data["staff"]).is_active
            assert session.get(VendorStaffRole, role_id).revoked_at is None
            vehicle = session.get(Vehicle, data["vehicle"])
            assert vehicle.status == "active" and vehicle.deleted_at is None


def test_sql_role_history_regrant_and_departure(pg_resources, pg_sessions):
    data = pg_resources
    with pg_sessions() as session:
        old = session.scalar(select(VendorStaffRole).where(VendorStaffRole.staff_id == data["staff"], VendorStaffRole.role_code == "courier"))
        old_id = old.id
        VendorStaffService.revoke_role(session, data["owner"], data["staff"], old_id)
        new_role = VendorStaffService.assign_role(session, data["owner"], data["staff"], "courier")
        assert new_role.id != old_id
        with pytest.raises(DBAPIError, match="değiştirilemez"):
            session.execute(update(VendorStaffRole).where(VendorStaffRole.id == old_id).values(role_code="quality_control"))
        session.rollback()
        result = VendorStaffService.update_status(session, data["owner"], data["staff"], "left")
        assert result["left_at"] is not None
        assert all(role.revoked_at is not None for role in result["roles"])
        assert session.get(VendorStaffRole, old_id).revoked_by == data["owner"]


def test_sql39_transport_assignment_history_and_sql40_start_guard(pg_resources, pg_sessions):
    data = pg_resources
    with pg_sessions() as session:
        task = TransportTaskService.create_task(session, data["owner"], task_body(data))
        task_id = task.id
        with pytest.raises(DBAPIError, match="Atama bilgileri değiştirilemez"):
            session.execute(update(TransportTask).where(TransportTask.id == task_id).values(assigned_by=data["courier"]))
        session.rollback()
        with pytest.raises(DBAPIError, match="silinemez"):
            session.execute(delete(TransportTask).where(TransportTask.id == task_id))
        session.rollback()
        # API bu pasifleştirmeyi engeller; doğrudan SQL kullanan istemciyi de
        # SQL 40'ın görev başlatma tetikleyicisinin durdurduğunu doğrula.
        session.get(Vehicle, data["vehicle"]).status = "maintenance"
        session.commit()
        with pytest.raises(DBAPIError, match="araç aktif olmalıdır"):
            session.execute(update(TransportTask).where(TransportTask.id == task_id).values(status="in_progress"))
        session.rollback()
        assert session.get(TransportTask, task_id).status == "assigned"
