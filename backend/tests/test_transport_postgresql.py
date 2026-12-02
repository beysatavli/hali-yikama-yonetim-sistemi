"""Gamze'nin SQL şemasıyla gerçek PostgreSQL kontrolü.

TEST_POSTGRES_ADMIN_URL ayarlanırsa benzersiz, geçici bir veritabanı oluşturur
ve yalnızca o veritabanını sonunda kaldırır. Uygulamanın DATABASE_URL'sini kullanmaz.
SQL kaynakları yerel Git nesnelerinden okunur; önce `git fetch origin` gerekir.
"""

import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg import sql
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import sessionmaker

from app.auth.jwt import create_access_token
from app.database import get_db
from app.main import app
from app.models.appointment import Appointment
from app.models.order import Order
from app.models.order_address import OrderAddress
from app.models.transport_task import TransportTask, TransportTaskStatusHistory
from app.models.user import User
from app.models.vehicle import Vehicle
from app.models.vendor import Vendor
from app.models.vendor_staff import VendorStaff, VendorStaffRole
from app.models.vendor_time_slot import VendorTimeSlot
from app.services.transport_task_service import TransportTaskService


SCHEMA_COMMIT = "60839d3488595e8c6542a796006917d40860a4ae"  # SQL 01–44
REPOSITORY = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def pg_sessions(request):
    admin_url = os.getenv("TEST_POSTGRES_ADMIN_URL")
    if not admin_url:
        pytest.skip("TEST_POSTGRES_ADMIN_URL ile ayrı PostgreSQL test ortamını etkinleştirin.")
    url = make_url(admin_url)
    database_name = "hali_transport_test_" + uuid4().hex
    admin_dsn = url.set(drivername="postgresql").render_as_string(hide_password=False)
    test_url = url.set(drivername="postgresql+psycopg", database=database_name)
    with psycopg.connect(admin_dsn, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(database_name)))
        engine = create_engine(test_url)
        try:
            files = subprocess.check_output(
                ["git", "ls-tree", "-r", "--name-only", SCHEMA_COMMIT, "database/"], cwd=REPOSITORY, text=True,
            ).splitlines()
            with psycopg.connect(test_url.set(drivername="postgresql").render_as_string(hide_password=False), autocommit=True) as conn:
                # Yükseltme regresyonu aynı kaynak commit'in eski 01–40
                # kurulumunu kullanır; diğer bütün koşular güncel 01–44'tür.
                last_step = getattr(request, "param", 44)
                for path in sorted(p for p in files if p.endswith(".sql") and int(Path(p).name[:2]) <= last_step):
                    source = subprocess.check_output(["git", "show", f"{SCHEMA_COMMIT}:{path}"], cwd=REPOSITORY, text=True)
                    conn.execute(source)
            yield sessionmaker(bind=engine, autoflush=False)
        finally:
            engine.dispose()
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(database_name)))


@pytest.fixture()
def pg_logistics(pg_sessions):
    now = datetime.now(timezone.utc)
    with pg_sessions() as session:
        users = [User(full_name="Test Kullanıcı", phone_number=uuid4().hex[:20], password_hash="unused") for _ in range(3)]
        session.add_all(users)
        session.flush()
        owner, courier, customer = users
        vendor = Vendor(owner_user_id=owner.id, company_name="SQL Test Firması", phone_number="5550000000",
                        status="approved", reviewed_by=owner.id, reviewed_at=now)
        session.add(vendor)
        session.flush()
        staff = VendorStaff(vendor_id=vendor.id, user_id=courier.id)
        vehicle = Vehicle(vendor_id=vendor.id, license_plate=uuid4().hex[:15].upper())
        slot = VendorTimeSlot(vendor_id=vendor.id, slot_type="pickup", starts_at=now + timedelta(days=1),
                              ends_at=now + timedelta(days=1, hours=1), max_appointments=5)
        session.add_all([staff, vehicle, slot])
        session.flush()
        session.add(VendorStaffRole(staff_id=staff.id, role_code="courier", assigned_by=owner.id))
        appointments = []
        for _ in range(2):
            order = Order(customer_id=customer.id, vendor_id=vendor.id, status="pickup_scheduled")
            session.add(order)
            session.flush()
            address = OrderAddress(order_id=order.id, address_type="pickup", recipient_name="Müşteri",
                                   recipient_phone="5550000000", city_name="İstanbul", district_name="Kadıköy",
                                   neighborhood="Moda", address_line="Test Sokak No 1")
            session.add(address)
            session.flush()
            appointment = Appointment(order_id=order.id, vendor_id=vendor.id, time_slot_id=slot.id, address_id=address.id,
                                      appointment_type="pickup", requested_by=customer.id)
            session.add(appointment)
            session.flush()
            # Gerçek 35. SQL tetikleyicisi onay zamanını kendisi doldurur.
            appointment.status = "confirmed"
            appointment.confirmed_by = owner.id
            session.flush()
            appointments.append(appointment.id)
        session.commit()
        return {"owner": owner.id, "courier": courier.id, "vendor": vendor.id,
                "staff": staff.id, "vehicle": vehicle.id, "appointments": appointments}


def task_data(data, appointment_index=0):
    return {"appointment_id": data["appointments"][appointment_index], "staff_id": data["staff"], "vehicle_id": data["vehicle"]}


def test_real_sql_api_lifecycle(pg_sessions, pg_logistics):
    data = pg_logistics

    def override_db():
        with pg_sessions() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    try:
        client = TestClient(app)
        owner = {"Authorization": "Bearer " + create_access_token({"user_id": data["owner"], "roles": ["vendor_owner"]})}
        courier = {"Authorization": "Bearer " + create_access_token({"user_id": data["courier"], "roles": ["courier"]})}
        response = client.post("/api/transport-tasks/", headers=owner, json=task_data(data))
        assert response.status_code == 201, response.text
        task_id = response.json()["id"]
        assert client.post("/api/transport-tasks/", headers=owner, json=task_data(data)).status_code == 409
        for status in ("in_progress", "completed"):
            response = client.patch(f"/api/transport-tasks/{task_id}/status", headers=courier, json={"status": status})
            assert response.status_code == 200, response.text
        assert client.get(f"/api/transport-tasks/{task_id}", headers=courier).json()["assigned_by"] == data["owner"]
        history = client.get(f"/api/transport-tasks/{task_id}/history", headers=courier)
        assert history.status_code == 200, history.text
        assert [(row["old_status"], row["new_status"]) for row in history.json()] == [
            (None, "assigned"), ("assigned", "in_progress"), ("in_progress", "completed"),
        ]
        with pg_sessions() as session:
            appointment = session.get(Appointment, data["appointments"][0])
            assert appointment.status == "completed"
            assert session.get(Order, appointment.order_id).status == "pickup_scheduled"
            labels = session.execute(text(
                "SELECT onceki_durum, yeni_durum FROM transport_task_history_view "
                "WHERE gorev_no = :id ORDER BY kayit_no"
            ), {"id": task_id}).all()
            assert labels == [("İlk kayıt", "Atandı"), ("Atandı", "Başladı"), ("Başladı", "Tamamlandı")]
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_real_sql_partial_unique_index_and_vendor_foreign_keys(pg_sessions, pg_logistics):
    data = pg_logistics
    with pg_sessions() as session:
        task = TransportTaskService.create_task(session, data["owner"], task_data(data))
        first_id = task.id
        with pytest.raises(IntegrityError):
            session.add(TransportTask(vendor_id=data["vendor"], assigned_by=data["owner"], **task_data(data)))
            session.commit()
        session.rollback()
        TransportTaskService.update_status(session, data["owner"], first_id, "cancelled")
        new_task = TransportTaskService.create_task(session, data["owner"], task_data(data))
        assert new_task.id != first_id
        with pytest.raises(DBAPIError, match="onaylanmış bir randevu"):
            session.add(TransportTask(vendor_id=data["vendor"] + 999999, assigned_by=data["owner"], **task_data(data, 1)))
            session.commit()
        session.rollback()


@pytest.mark.parametrize("same_appointment", [True, False])
def test_concurrent_assignments_have_exactly_one_winner(pg_sessions, pg_logistics, same_appointment):
    data = pg_logistics
    barrier = Barrier(2)

    def assign(index):
        with pg_sessions() as session:
            barrier.wait(timeout=10)
            try:
                TransportTaskService.create_task(session, data["owner"], task_data(data, index))
                return "created"
            except ValueError:
                session.rollback()
                return "conflict"

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(assign, 0), pool.submit(assign, 0 if same_appointment else 1)]
        assert sorted(f.result(timeout=20) for f in futures) == ["conflict", "created"]


def test_new_models_match_sql_columns_and_catalog_seed_is_repeatable(pg_sessions):
    engine = pg_sessions.kw["bind"]
    inspector = inspect(engine)
    for model in (Appointment, Vehicle, VendorTimeSlot, TransportTask, TransportTaskStatusHistory):
        actual = {c["name"]: c for c in inspector.get_columns(model.__tablename__)}
        assert set(actual) == set(model.__table__.columns.keys())
        for column in model.__table__.columns:
            assert actual[column.name]["nullable"] == column.nullable
            assert str(actual[column.name]["type"].compile(dialect=engine.dialect)) == str(column.type.compile(dialect=engine.dialect))
    seed = subprocess.check_output(["git", "show", f"{SCHEMA_COMMIT}:database/36_seed_carpet_types.sql"], cwd=REPOSITORY, text=True)
    with engine.connect() as connection:
        before = connection.exec_driver_sql("SELECT id, code, name, is_active FROM carpet_types ORDER BY id").all()
    with psycopg.connect(engine.url.set(drivername="postgresql").render_as_string(hide_password=False), autocommit=True) as conn:
        conn.execute(seed)
    with engine.connect() as connection:
        after = connection.exec_driver_sql("SELECT id, code, name, is_active FROM carpet_types ORDER BY id").all()
    assert before == after
    assert len(after) == 7


def test_direct_sql_completion_finishes_appointment_and_logs_history(pg_sessions, pg_logistics):
    data = pg_logistics
    with pg_sessions() as session:
        task = TransportTaskService.create_task(session, data["owner"], task_data(data))
        for status in ("in_progress", "completed"):
            session.execute(text("UPDATE transport_tasks SET status = :status WHERE id = :id"),
                            {"id": task.id, "status": status})
        session.commit()
        assert session.get(Appointment, data["appointments"][0]).status == "completed"
        assert [row.new_status for row in TransportTaskService.task_history(session, data["owner"], task.id)] == [
            "assigned", "in_progress", "completed",
        ]


@pytest.mark.parametrize("statement", [
    "UPDATE transport_task_status_history SET new_status = 'cancelled' WHERE task_id = :id",
    "DELETE FROM transport_task_status_history WHERE task_id = :id",
    "TRUNCATE transport_task_status_history",
])
def test_real_sql_history_is_immutable(pg_sessions, pg_logistics, statement):
    data = pg_logistics
    with pg_sessions() as session:
        task_id = TransportTaskService.create_task(session, data["owner"], task_data(data)).id
        with pytest.raises(DBAPIError) as error:
            session.execute(text(statement), {"id": task_id})
            session.commit()
        assert error.value.orig.sqlstate == "P0001"
        session.rollback()
        history = TransportTaskService.task_history(session, data["owner"], task_id)
        assert [(row.old_status, row.new_status) for row in history] == [(None, "assigned")]


def test_appointment_cancel_cancels_assigned_task_and_logs_once(pg_sessions, pg_logistics):
    data = pg_logistics
    with pg_sessions() as session:
        task_id = TransportTaskService.create_task(session, data["owner"], task_data(data)).id
        session.execute(text("UPDATE appointments SET status = 'cancelled' WHERE id = :id"),
                        {"id": data["appointments"][0]})
        session.commit()
        assert session.get(TransportTask, task_id).status == "cancelled"
        assert [row.new_status for row in TransportTaskService.task_history(session, data["owner"], task_id)] == [
            "assigned", "cancelled",
        ]


def test_appointment_cancel_and_task_start_are_serialized(pg_sessions, pg_logistics):
    data = pg_logistics
    with pg_sessions() as session:
        task_id = TransportTaskService.create_task(session, data["owner"], task_data(data)).id
    barrier = Barrier(2)

    def start():
        with pg_sessions() as session:
            barrier.wait(timeout=10)
            try:
                TransportTaskService.update_status(session, data["courier"], task_id, "in_progress")
                return "started"
            except ValueError:
                session.rollback()
                return "blocked"

    def cancel():
        with pg_sessions() as session:
            barrier.wait(timeout=10)
            try:
                session.execute(text("UPDATE appointments SET status = 'cancelled' WHERE id = :id"),
                                {"id": data["appointments"][0]})
                session.commit()
                return "cancelled"
            except DBAPIError as error:
                assert error.orig.sqlstate == "P0001"  # İş kuralı; deadlock kabul edilmez.
                session.rollback()
                return "blocked"

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(start), pool.submit(cancel)]
        results = [future.result(timeout=20) for future in futures]
    assert results in [["started", "blocked"], ["blocked", "cancelled"]]
    with pg_sessions() as session:
        task = session.get(TransportTask, task_id)
        appointment = session.get(Appointment, data["appointments"][0])
        assert (task.status, appointment.status) in [("in_progress", "confirmed"), ("cancelled", "cancelled")]


@pytest.mark.parametrize("completion_endpoint", ["status", "complete-pickup"])
def test_finish_failure_returns_409_and_rolls_back_task_appointment_and_history(pg_sessions, pg_logistics, completion_endpoint):
    data = pg_logistics
    with pg_sessions() as session:
        task_id = TransportTaskService.create_task(session, data["owner"], task_data(data)).id
        TransportTaskService.update_status(session, data["courier"], task_id, "in_progress")
        session.execute(text("""
            CREATE FUNCTION test_reject_appointment_completion() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'test-only completion failure'; END; $$;
            CREATE TRIGGER test_reject_completion BEFORE UPDATE OF status ON appointments
            FOR EACH ROW WHEN (NEW.status = 'completed')
            EXECUTE FUNCTION test_reject_appointment_completion();
        """))
        session.commit()

    def override_db():
        with pg_sessions() as session:
            yield session

    app.dependency_overrides[get_db] = override_db
    try:
        client = TestClient(app)
        token = {"Authorization": "Bearer " + create_access_token({"user_id": data["courier"], "roles": ["courier"]})}
        if completion_endpoint == "status":
            response = client.patch(f"/api/transport-tasks/{task_id}/status", headers=token, json={"status": "completed"})
        else:
            response = client.post(f"/api/transport-tasks/{task_id}/complete-pickup", headers=token)
        assert response.status_code == 409, response.text
        assert "test-only" not in response.text
        with pg_sessions() as session:
            assert session.get(TransportTask, task_id).status == "in_progress"
            assert session.get(Appointment, data["appointments"][0]).status == "confirmed"
            appointment = session.get(Appointment, data["appointments"][0])
            assert session.get(Order, appointment.order_id).status == "pickup_scheduled"
            assert [row.new_status for row in TransportTaskService.task_history(session, data["owner"], task_id)] == [
                "assigned", "in_progress",
            ]
    finally:
        app.dependency_overrides.pop(get_db, None)
        with pg_sessions() as session:
            session.execute(text("DROP TRIGGER test_reject_completion ON appointments"))
            session.execute(text("DROP FUNCTION test_reject_appointment_completion()"))
            session.commit()
