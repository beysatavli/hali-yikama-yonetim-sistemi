from uuid import uuid4

import pytest
from sqlalchemy import select

from app.auth.appointment_access import require_active_customer
from app.models.address import Address
from app.models.appointment import Appointment
from app.models.location import City, District
from app.models.order import Order
from app.models.transport_task import TransportTask
from app.models.user import User
from app.services.address_service import AddressService
from app.services.order_service import OrderService
from app.services.time_slot_service import occupied_capacity
from app.services.transport_task_service import TransportTaskService
from app.services.user_service import password_hash
from test_appointments_postgresql import make_confirmed_task, pg_booking, pg_client, race  # noqa: F401
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


def test_profile_update_and_password_change_use_account_in_token(pg_sessions, pg_booking, pg_client, monkeypatch):
    customer_id = pg_booking["customer"]
    customer = headers(customer_id, "customer")
    monkeypatch.setattr("app.routes.auth.engine", pg_sessions.kw["bind"])
    with pg_sessions() as session:
        user = session.get(User, customer_id)
        user.password_hash = password_hash.hash("old-password")
        other = session.get(User, pg_booking["owner"])
        duplicate_phone = other.phone_number
        other.email = f"{uuid4().hex}@example.com"
        duplicate_email = other.email.upper()
        session.commit()

    profile = "/api/users/me"
    phone = uuid4().hex[:20]
    response = pg_client.patch(profile, headers=customer, json={
        "full_name": "  Yeni Ad  ", "phone_number": phone, "email": " ad@example.com ",
    })
    assert response.status_code == 200, response.text
    assert response.json() == {
        "id": customer_id, "full_name": "Yeni Ad", "phone_number": phone,
        "email": "ad@example.com", "roles": ["customer"],
    }
    for field, value in (("phone_number", duplicate_phone), ("email", duplicate_email)):
        response = pg_client.patch(profile, headers=customer, json={field: value, "full_name": "Geri alınmalı"})
        assert response.status_code == 409, response.text
    for data in ({"roles": ["admin"]}, {"full_name": None}, {"email": "  "}, {"email": "geçersiz"}):
        assert pg_client.patch(profile, headers=customer, json=data).status_code == 422
    response = pg_client.patch(profile, headers=customer, json={"email": None})
    assert response.status_code == 200, response.text
    assert response.json()["email"] is None
    assert response.json()["full_name"] == "Yeni Ad"

    password = f"{profile}/password"
    response = pg_client.post(password, headers=customer, json={
        "current_password": "wrong", "new_password": "new-password",
    })
    assert response.status_code == 403, response.text
    response = pg_client.post(password, headers=customer, json={
        "current_password": "old-password", "new_password": "new-password",
    })
    assert response.status_code == 204, response.text
    for supplied, status in (("old-password", 401), ("new-password", 200)):
        assert pg_client.post("/api/auth/login", json={"phone_number": phone, "password": supplied}).status_code == status

    with pg_sessions() as session:
        session.get(User, customer_id).is_active = False
        session.commit()
    assert pg_client.patch(profile, headers=customer, json={"full_name": "Pasif Kullanıcı"}).status_code == 404
    assert pg_client.post(password, headers=customer, json={
        "current_password": "new-password", "new_password": "another-password",
    }).status_code == 404


@pytest.fixture()
def address_data(pg_sessions):
    with pg_sessions() as session:
        city = session.scalar(select(City).where(City.plate_code == "34"))
        if city is None:
            city = City(plate_code="34", name="İstanbul")
            session.add(city)
            session.flush()
        district = District(city_id=city.id, name=f"Kadıköy {uuid4().hex[:8]}")
        session.add(district)
        session.flush()
        data = {"district_id": district.id, "title": "Ev", "recipient_name": "Test Müşteri",
                "recipient_phone": "5551234567", "neighborhood": "Moda", "address_line": "Test Sokak No 1"}
        session.commit()
    return data


def test_addresses_validate_and_preserve_customer_ownership(pg_sessions, pg_booking, pg_client, address_data):
    path = "/api/addresses"
    customer = headers(pg_booking["customer"], "customer")
    foreign_customer = headers(pg_booking["owner"], "customer")
    with pg_sessions() as session:
        owner = session.get(User, pg_booking["owner"])
        owner.roles.extend(session.get(User, pg_booking["customer"]).roles)
        session.commit()
    response = pg_client.post(path, headers=customer, json={**address_data, "is_default": True})
    assert response.status_code == 201, response.text
    first = response.json()
    first_path = f"{path}/{first['id']}"
    response = pg_client.post(path, headers=customer, json={**address_data, "title": "Ofis", "is_default": True})
    assert response.status_code == 201, response.text
    second = response.json()
    assert second["city_name"] == "İstanbul"
    assert second["district_name"].startswith("Kadıköy")
    assert [a["id"] for a in pg_client.get(path, headers=customer).json()] == [second["id"], first["id"]]
    assert not pg_client.get(first_path, headers=customer).json()["is_default"]
    assert pg_client.get(path, headers=foreign_customer).json() == []
    for method in ("GET", "PATCH", "DELETE"):
        request = {"json": {"title": "Yeni"}} if method == "PATCH" else {}
        assert pg_client.request(method, first_path, headers=foreign_customer, **request).status_code == 404
    for data in ({"title": None}, {"latitude": 40}, {"longitude": 190}, {"user_id": pg_booking["owner"]}):
        assert pg_client.patch(first_path, headers=customer, json=data).status_code == 422
    assert pg_client.patch(first_path, headers=customer, json={"district_id": 2**63 - 1}).status_code == 404
    response = pg_client.patch(first_path, headers=customer, json={"latitude": 40, "longitude": 29, "is_default": True})
    assert response.status_code == 200, response.text
    assert response.json()["is_default"] and response.json()["longitude"] == 29
    assert pg_client.delete(first_path, headers=customer).status_code == 204
    assert pg_client.get(first_path, headers=customer).status_code == 404
    with pg_sessions() as session:
        saved = session.get(Address, first["id"])
        assert saved.deleted_at is not None and not saved.is_default


def test_concurrent_address_defaults_are_serialized(pg_sessions, pg_booking, address_data):
    user_id = pg_booking["customer"]

    def save(session):
        require_active_customer(session, user_id, lock=True)
        AddressService.save(session, user_id, {**address_data, "is_default": True})

    assert race(pg_sessions, [save, save]) == ["ok", "ok"]
    with pg_sessions() as session:
        rows = AddressService.list_addresses(session, user_id, 0, 10)
        assert [row.is_default for row in rows] == [True, False]


def test_customer_cancel_releases_slot_and_cancels_assigned_task(pg_sessions, pg_booking, pg_client):
    appointment_id, task_id = make_confirmed_task(pg_sessions, pg_booking)
    order_id = pg_booking["orders"][0]
    path = f"/api/orders/{order_id}/cancel"
    customer = headers(pg_booking["customer"], "customer")
    assert pg_client.patch(path).status_code == 401
    assert pg_client.patch(path, headers=headers(pg_booking["owner"], "vendor_owner")).status_code == 403
    with pg_sessions() as session:
        stranger = User(full_name="Diğer Müşteri", phone_number=uuid4().hex[:20], password_hash="unused",
                        roles=session.get(User, pg_booking["customer"]).roles)
        session.add(stranger)
        session.flush()
        stranger_headers = headers(stranger.id, "customer")
        session.commit()
    assert pg_client.patch(path, headers=stranger_headers).status_code == 404
    for _ in range(2):
        response = pg_client.patch(path, headers=customer)
        assert response.status_code == 200, response.text
        assert response.json()["status"] == "cancelled"
    with pg_sessions() as session:
        assert session.get(Appointment, appointment_id).status == "cancelled"
        assert session.get(TransportTask, task_id).status == "cancelled"
        assert occupied_capacity(session, pg_booking["slot"]) == 0


def test_customer_cancel_and_pickup_start_cannot_both_succeed(pg_sessions, pg_booking):
    appointment_id, task_id = make_confirmed_task(pg_sessions, pg_booking)
    order_id = pg_booking["orders"][0]

    def cancel(session):
        OrderService.cancel_customer_order(session, pg_booking["customer"], order_id)

    def start(session):
        TransportTaskService.update_status(session, pg_booking["courier"], task_id, "in_progress")

    assert race(pg_sessions, [cancel, start]) == ["conflict", "ok"]
    with pg_sessions() as session:
        state = (session.get(Order, order_id).status, session.get(Appointment, appointment_id).status,
                 session.get(TransportTask, task_id).status)
        assert state in {("cancelled", "cancelled", "cancelled"), ("pickup_scheduled", "confirmed", "in_progress")}


def test_customer_cancel_rejects_started_and_completed_pickup(pg_sessions, pg_booking, pg_client):
    appointment_id, task_id = make_confirmed_task(pg_sessions, pg_booking)
    order_id = pg_booking["orders"][0]
    customer = headers(pg_booking["customer"], "customer")
    path = f"/api/orders/{order_id}/cancel"
    courier = pg_booking["courier"]
    with pg_sessions() as session:
        TransportTaskService.update_status(session, courier, task_id, "in_progress")
    assert pg_client.patch(path, headers=customer).status_code == 409
    with pg_sessions() as session:
        assert session.get(Appointment, appointment_id).status == "confirmed"
        TransportTaskService.complete_pickup(session, courier, task_id)
    assert pg_client.patch(path, headers=customer).status_code == 409
