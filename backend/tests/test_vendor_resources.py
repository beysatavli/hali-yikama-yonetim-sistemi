from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from app.auth.jwt import decode_access_token
from app.models.role import Role
from app.models.transport_task import TransportTask
from app.models.user import User
from app.models.vehicle import Vehicle
from app.models.vendor import Vendor
from app.models.vendor_staff import VendorStaff, VendorStaffRole
from app.services.user_service import password_hash
from test_security_integration import env  # noqa: F401
from test_transport_tasks import headers, logistics  # noqa: F401


PASSWORD = "staff-test-password"
TEST_HASH = password_hash.hash(PASSWORD)


@pytest.fixture()
def resources(logistics):
    client, sessions = logistics
    with sessions() as session:
        customer = session.scalar(select(Role).where(Role.code == "customer"))
        courier = session.get(User, 3)
        courier.roles.append(customer)
        courier.password_hash = TEST_HASH
        session.add_all([
            User(id=i, full_name=f"Yeni Personel {i}", phone_number=f"555111{i:04d}",
                 password_hash=TEST_HASH, roles=[customer]) for i in (8, 9)
        ])
        session.add(VendorStaffRole(staff_id=104, role_code="vendor_manager", assigned_by=1))
        session.commit()
    return client, sessions


def add_member(client, *, user_id=8, roles=None, actor=1):
    return client.post("/api/vendor-staff/vendor/1", headers=headers(actor, "vendor_owner"),
                       json={"user_id": user_id, "roles": roles or ["courier"]})


def login(client, user_id):
    response = client.post("/api/auth/login", json={"phone_number": f"555111{user_id:04d}", "password": PASSWORD})
    assert response.status_code == 200, response.text
    return response.json(), {"Authorization": "Bearer " + response.json()["access_token"]}


def assign_task(client, *, staff_id=101, vehicle_id=1):
    response = client.post("/api/transport-tasks/", headers=headers(1, "vendor_owner"), json={
        "appointment_id": 1, "staff_id": staff_id, "vehicle_id": vehicle_id,
    })
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_member_roles_login_vehicle_and_transport_work_without_manual_sql(resources):
    client, sessions = resources
    before, _ = login(client, 8)
    assert before["user"]["roles"] == ["customer"]
    response = add_member(client)
    assert response.status_code == 201, response.text
    staff = response.json()
    assert staff["user_id"] == 8
    assert staff["roles"][0]["assigned_by"] == 1
    logged_in, token = login(client, 8)
    assert set(logged_in["user"]["roles"]) == {"customer", "courier"}
    assert set(decode_access_token(logged_in["access_token"])["roles"]) == {"customer", "courier"}
    assert set(client.get("/api/users/me", headers=token).json()["roles"]) == {"customer", "courier"}
    with sessions() as session:
        assert [role.code for role in session.get(User, 8).roles] == ["customer"]
    vehicle = client.post("/api/vehicles/vendor/1", headers=headers(1, "vendor_owner"), json={
        "license_plate": "34 xyz 123", "capacity_sqm": "80.500",
    })
    assert vehicle.status_code == 201, vehicle.text
    assert vehicle.json()["license_plate"] == "34XYZ123"
    task_id = assign_task(client, staff_id=staff["id"], vehicle_id=vehicle.json()["id"])
    assert client.get(f"/api/transport-tasks/{task_id}", headers=token).status_code == 200
    for state in ("in_progress", "completed"):
        assert client.patch(f"/api/transport-tasks/{task_id}/status", headers=token, json={"status": state}).status_code == 200


def test_role_revocation_and_regrant_preserve_history_and_old_token_loses_access(resources):
    client, _ = resources
    _, token = login(client, 3)
    member = client.get("/api/vendor-staff/101", headers=headers(1, "vendor_owner")).json()
    old_role = next(role for role in member["roles"] if role["role_code"] == "courier")
    url = f"/api/vendor-staff/101/roles/{old_role['id']}/revoke"
    response = client.patch(url, headers=headers(1, "vendor_owner"))
    assert response.status_code == 200, response.text
    assert response.json()["revoked_by"] == 1
    assert response.json()["revoked_at"]
    assert client.get("/api/transport-tasks/vendor/1", headers=token).status_code == 403
    assert login(client, 3)[0]["user"]["roles"] == ["customer"]
    assert client.patch(url, headers=headers(1, "vendor_owner")).status_code == 409
    new = client.post("/api/vendor-staff/101/roles", headers=headers(1, "vendor_owner"), json={"role_code": "courier"})
    assert new.status_code == 201
    assert new.json()["id"] != old_role["id"]
    history = client.get("/api/vendor-staff/101", headers=headers(1, "vendor_owner")).json()["roles"]
    assert len(history) == 2
    assert history[0]["revoked_at"] is not None


@pytest.mark.parametrize("role", ["admin", "super_admin", "vendor_owner", "unknown"])
def test_api_cannot_assign_platform_or_owner_roles(resources, role):
    client, _ = resources
    assert add_member(client, roles=[role]).status_code == 422
    assert client.post("/api/vendor-staff/101/roles", headers=headers(1, "vendor_owner"), json={"role_code": role}).status_code == 422


def test_manager_cannot_promote_self_or_manage_peers(resources):
    client, _ = resources
    manager = headers(6, "vendor_manager")
    assert add_member(client, actor=6, roles=["vendor_manager"]).status_code == 403
    assert add_member(client, actor=6).status_code == 201
    assert client.post("/api/vendor-staff/104/roles", headers=manager, json={"role_code": "quality_control"}).status_code == 403
    assert client.patch("/api/vendor-staff/104/status", headers=manager, json={"status": "inactive"}).status_code == 403
    peer = add_member(client, user_id=9, roles=["vendor_manager"]).json()
    assert client.patch(f"/api/vendor-staff/{peer['id']}/status", headers=manager, json={"status": "left"}).status_code == 403
    assert client.post("/api/vendor-staff/101/roles", headers=manager, json={"role_code": "vendor_manager"}).status_code == 403


def test_manager_can_manage_regular_staff_and_owner_can_manage_manager(resources):
    client, _ = resources
    member = add_member(client, actor=6)
    assert member.status_code == 201, member.text
    staff_id = member.json()["id"]
    assert client.post(f"/api/vendor-staff/{staff_id}/roles", headers=headers(6, "vendor_manager"), json={"role_code": "quality_control"}).status_code == 201
    assert client.patch(f"/api/vendor-staff/{staff_id}/status", headers=headers(6, "vendor_manager"), json={"status": "inactive"}).status_code == 200
    assert client.patch("/api/vendor-staff/104/status", headers=headers(1, "vendor_owner"), json={"status": "inactive"}).status_code == 200
    assert add_member(client, user_id=9, actor=6).status_code == 403


def test_owner_account_cannot_be_added_or_modified_as_staff(resources):
    client, sessions = resources
    assert add_member(client, user_id=1).status_code == 403
    with sessions() as session:
        session.add(VendorStaff(id=105, vendor_id=1, user_id=1))
        session.commit()
    assert client.patch("/api/vendor-staff/105/status", headers=headers(1, "vendor_owner"), json={"status": "left"}).status_code == 403


@pytest.mark.parametrize("actor,role", [(2, "vendor_owner"), (3, "courier"), (8, "customer")])
def test_staff_and_vehicle_management_enforce_vendor_isolation(resources, actor, role):
    client, _ = resources
    token = headers(actor, role)
    assert add_member(client, actor=actor).status_code == 403
    for path in ("/api/vendor-staff/vendor/1", "/api/vendor-staff/101", "/api/vehicles/vendor/1", "/api/vehicles/1"):
        assert client.get(path, headers=token).status_code == 403
    assert client.post("/api/vehicles/vendor/1", headers=token, json={"license_plate": "34XYZ100"}).status_code == 403
    assert client.patch("/api/vehicles/1", headers=token, json={"status": "maintenance"}).status_code == 403


def test_unauthenticated_resource_requests_are_rejected(resources):
    client, _ = resources
    for path in ("/api/vendor-staff/me", "/api/vendor-staff/vendor/1", "/api/vehicles/vendor/1"):
        assert client.get(path).status_code == 401
    assert client.post("/api/vendor-staff/vendor/1", json={"user_id": 8, "roles": ["courier"]}).status_code == 401


def test_staff_pause_reactivation_and_departure_preserve_role_history(resources):
    client, _ = resources
    member = add_member(client).json()
    staff_id, role_id = member["id"], member["roles"][0]["id"]
    url = f"/api/vendor-staff/{staff_id}/status"
    owner = headers(1, "vendor_owner")
    paused = client.patch(url, headers=owner, json={"status": "inactive"})
    assert paused.status_code == 200
    assert paused.json()["roles"][0]["revoked_at"] is None
    assert login(client, 8)[0]["user"]["roles"] == ["customer"]
    assert client.patch(url, headers=owner, json={"status": "active"}).status_code == 200
    assert "courier" in login(client, 8)[0]["user"]["roles"]
    left = client.patch(url, headers=owner, json={"status": "left"})
    assert left.status_code == 200, left.text
    assert left.json()["left_at"]
    assert left.json()["is_active"] is False
    assert left.json()["roles"][0]["id"] == role_id
    assert left.json()["roles"][0]["revoked_by"] == 1
    assert client.patch(url, headers=owner, json={"status": "active"}).status_code == 409
    assert add_member(client).status_code == 409
    assert client.post(f"/api/vendor-staff/{staff_id}/roles", headers=owner, json={"role_code": "courier"}).status_code == 409


@pytest.mark.parametrize("state", ["assigned", "in_progress"])
def test_open_transport_blocks_staff_and_vehicle_changes(resources, state):
    client, _ = resources
    task_id = assign_task(client)
    if state == "in_progress":
        assert client.patch(f"/api/transport-tasks/{task_id}/status", headers=headers(3, "courier"), json={"status": state}).status_code == 200
    owner = headers(1, "vendor_owner")
    member = client.get("/api/vendor-staff/101", headers=owner).json()
    courier_role = member["roles"][0]["id"]
    for status in ("inactive", "left"):
        assert client.patch("/api/vendor-staff/101/status", headers=owner, json={"status": status}).status_code == 409
    assert client.patch(f"/api/vendor-staff/101/roles/{courier_role}/revoke", headers=owner).status_code == 409
    for change in ({"status": "maintenance"}, {"capacity_sqm": "12.000"}, {"license_plate": "34NEW123"}):
        assert client.patch("/api/vehicles/1", headers=owner, json=change).status_code == 409
    assert client.delete("/api/vehicles/1", headers=owner).status_code == 409
    assert client.patch("/api/vehicles/1", headers=owner, json={"notes": "Operasyon notu"}).status_code == 200


def test_archival_and_plate_history_after_cancelled_task(resources):
    client, sessions = resources
    task_id = assign_task(client)
    owner = headers(1, "vendor_owner")
    assert client.patch(f"/api/transport-tasks/{task_id}/status", headers=owner, json={"status": "cancelled"}).status_code == 200
    assert client.patch("/api/vehicles/1", headers=owner, json={"license_plate": "34NEW123"}).status_code == 409
    response = client.delete("/api/vehicles/1", headers=owner)
    assert response.status_code == 200
    assert response.json()["status"] == "inactive"
    assert response.json()["deleted_at"]
    assert client.patch("/api/vehicles/1", headers=owner, json={"status": "active"}).status_code == 409
    assert 1 not in {v["id"] for v in client.get("/api/vehicles/vendor/1", headers=owner).json()}
    assert 1 in {v["id"] for v in client.get("/api/vehicles/vendor/1?include_archived=true", headers=owner).json()}
    with sessions() as session:
        assert session.get(TransportTask, task_id).vehicle_id == 1


def test_vehicle_patch_and_plate_normalization_before_assignment(resources):
    client, _ = resources
    token = headers(6, "vendor_manager")
    response = client.post("/api/vehicles/vendor/1", headers=token, json={"license_plate": " 34 abc 111 ", "brand": " Marka ", "capacity_sqm": "20.123"})
    assert response.status_code == 201, response.text
    vehicle = response.json()
    assert vehicle["license_plate"] == "34ABC111"
    assert vehicle["brand"] == "Marka"
    changed = client.patch(f"/api/vehicles/{vehicle['id']}", headers=token, json={"license_plate": "34 def 222", "brand": None, "capacity_sqm": None, "status": "maintenance"})
    assert changed.status_code == 200, changed.text
    assert changed.json()["license_plate"] == "34DEF222"
    assert changed.json()["brand"] is None
    assert changed.json()["capacity_sqm"] is None
    assert client.post("/api/vehicles/vendor/1", headers=token, json={"license_plate": "34def222"}).status_code == 409


@pytest.mark.parametrize("field,value,expected", [
    ("license_plate", "34 new 123", "34NEW123"),
    ("brand", "  Yeni Marka  ", "Yeni Marka"),
    ("model", "  Yeni Model  ", "Yeni Model"),
    ("brand", None, None),
    ("model", None, None),
])
def test_vehicle_patch_normalizes_and_persists_each_field(resources, field, value, expected):
    client, _ = resources
    owner = headers(1, "vendor_owner")
    response = client.patch("/api/vehicles/1", headers=owner, json={field: value})
    assert response.status_code == 200, response.text
    assert response.json()[field] == expected
    assert client.get("/api/vehicles/1", headers=owner).json()[field] == expected


@pytest.mark.parametrize("data", [
    {"license_plate": "x"}, {"license_plate": "34-ABC-123"},
    {"license_plate": "34ABC123", "capacity_sqm": "NaN"},
    {"license_plate": "34ABC123", "capacity_sqm": "Infinity"},
    {"license_plate": "34ABC123", "capacity_sqm": 0},
    {"license_plate": "34ABC123", "capacity_sqm": "1.1234"},
    {"license_plate": "34ABC123", "brand": "   "},
    {"license_plate": "34ABC123", "vendor_id": 2},
    {"license_plate": "34ABC123", "deleted_at": "2030-01-01T00:00:00Z"},
])
def test_invalid_vehicle_input_is_rejected(resources, data):
    client, _ = resources
    assert client.post("/api/vehicles/vendor/1", headers=headers(1, "vendor_owner"), json=data).status_code == 422


@pytest.mark.parametrize("data", [{}, {"status": None}, {"license_plate": None}, {"id": 2}, {"status": "sold"}, {"model": " "}])
def test_invalid_vehicle_patches_are_rejected(resources, data):
    client, _ = resources
    assert client.patch("/api/vehicles/1", headers=headers(1, "vendor_owner"), json=data).status_code == 422


@pytest.mark.parametrize("data", [
    {"user_id": 8, "roles": []}, {"user_id": 8, "roles": ["courier", "courier"]},
    {"user_id": 8, "roles": ["courier"], "vendor_id": 2},
    {"user_id": 8, "roles": ["courier"], "joined_at": "2030-01-01T00:00:00Z"},
    {"user_id": 0, "roles": ["courier"]},
])
def test_membership_protected_fields_and_duplicate_roles(resources, data):
    client, _ = resources
    assert client.post("/api/vendor-staff/vendor/1", headers=headers(1, "vendor_owner"), json=data).status_code == 422


def test_own_memberships_are_scoped_and_management_responses_omit_secrets(resources):
    client, _ = resources
    add_member(client)
    _, token = login(client, 8)
    response = client.get("/api/vendor-staff/me", headers=token)
    assert response.status_code == 200
    assert {s["user_id"] for s in response.json()} == {8}
    text = response.text
    assert "password" not in text and "phone_number" not in text and "email" not in text
    assert len(client.get("/api/vendor-staff/vendor/1?limit=1", headers=headers(1, "vendor_owner")).json()) == 1


def test_revoking_one_vendor_role_does_not_remove_another_vendor_membership(resources):
    client, sessions = resources
    with sessions() as session:
        other = VendorStaff(vendor_id=2, user_id=3)
        session.add(other)
        session.flush()
        session.add(VendorStaffRole(staff_id=other.id, role_code="courier", assigned_by=2))
        session.commit()
    owner = headers(1, "vendor_owner")
    role_id = client.get("/api/vendor-staff/101", headers=owner).json()["roles"][0]["id"]
    assert client.patch(f"/api/vendor-staff/101/roles/{role_id}/revoke", headers=owner).status_code == 200
    data, token = login(client, 3)
    assert data["user"]["roles"].count("courier") == 1
    assert client.get("/api/transport-tasks/vendor/1", headers=token).status_code == 403
    assert client.get("/api/transport-tasks/vendor/2", headers=token).status_code == 200


@pytest.mark.parametrize("target", ["user", "vendor", "staff"])
def test_inactive_accounts_and_revoked_manager_memberships_block_writes(resources, target):
    client, sessions = resources
    with sessions() as session:
        if target == "user":
            session.get(User, 6).is_active = False
        elif target == "vendor":
            session.get(Vendor, 1).status = "suspended"
        else:
            session.get(VendorStaff, 104).is_active = False
        session.commit()
    assert add_member(client, actor=6).status_code == 403
    assert client.post("/api/vehicles/vendor/1", headers=headers(6, "vendor_manager"), json={"license_plate": "34XYZ100"}).status_code == 403


def test_inactive_candidate_and_duplicate_role_membership_are_rejected(resources):
    client, sessions = resources
    with sessions() as session:
        session.get(User, 8).is_active = False
        session.commit()
    assert add_member(client).status_code == 409
    assert add_member(client, user_id=3).status_code == 409
    assert client.post("/api/vendor-staff/101/roles", headers=headers(1, "vendor_owner"), json={"role_code": "courier"}).status_code == 409
    assert client.get("/api/vendor-staff/me", headers=headers(8, "customer")).status_code == 403
