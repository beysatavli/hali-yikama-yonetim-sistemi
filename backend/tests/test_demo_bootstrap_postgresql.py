"""Demo kurulumunu mevcut verileri koruyarak güncel şemaya yükseltir."""

import hashlib

import pytest
from sqlalchemy import select, text

from app.models.appointment import Appointment
from app.models.carpet_type import CarpetType
from app.models.customer_feedback import UserNotification
from app.models.location import District
from app.models.notification_delivery import NotificationDelivery, UserNotificationChannel
from app.models.order import Order
from app.models.transport_task import TransportTask
from app.models.user import User
from app.models.vendor import Vendor
from app.scripts import bootstrap_demo, seed_demo
from app.services.transport_task_service import TransportTaskService
from test_appointments_postgresql import pg_client  # noqa: F401
from test_transport_postgresql import pg_logistics, pg_sessions, task_data  # noqa: F401


FULL_SCHEMA = len(bootstrap_demo.schema_files())


def test_demo_seed_provides_two_comparable_vendors(pg_sessions, pg_client, monkeypatch):
    monkeypatch.setattr(seed_demo, "SessionLocal", pg_sessions)
    monkeypatch.setattr(seed_demo, "require_demo_database", lambda: None)
    seed_demo.seed_demo()
    seed_demo.seed_demo()

    with pg_sessions() as session:
        vendor_ids = session.scalars(select(Vendor.id).where(
            Vendor.company_name.in_(("Moda Halı Bakım", "Cadde Halı Bakım")),
        )).all()
        district_id = session.scalar(select(District.id).where(District.name == "Kadıköy"))
        carpet_type_id = session.scalar(select(CarpetType.id).where(CarpetType.code == "wool"))

    assert len(vendor_ids) == 2
    response = pg_client.get("/api/vendors/compare", params={
        "vendor_ids": vendor_ids, "district_id": district_id, "carpet_type_id": carpet_type_id, "area_sqm": 6,
    })
    assert response.status_code == 200, response.text
    comparison = response.json()
    assert not comparison["unavailable_vendor_ids"]
    assert {item["company_name"]: item["estimated_total_amount"] for item in comparison["items"]} == {
        "Moda Halı Bakım": "840.00",
        "Cadde Halı Bakım": "790.00",
    }


@pytest.mark.parametrize(
    ("pg_sessions", "old_step"),
    [(40, 40), (44, 44), (60, 60), (61, 61), (67, 67), (68, 68), (75, 75), (76, 76),
     (FULL_SCHEMA, FULL_SCHEMA)],
    indirect=["pg_sessions"],
)
def test_demo_upgrade_preserves_records_and_skips_installed_steps(pg_sessions, pg_logistics, monkeypatch, old_step):
    data = pg_logistics
    schema_files = bootstrap_demo.schema_files()
    old_files = schema_files[:old_step]
    old_hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in old_files}
    if bootstrap_demo.CARPET_PROFILE_MEDIA_SQL in old_files:
        old_hashes[bootstrap_demo.CARPET_PROFILE_MEDIA_SQL.name] = bootstrap_demo.ORIGINAL_CARPET_PROFILE_MEDIA_SHA256
    numbered_notification_file = 60 <= old_step <= 61
    if 60 <= old_step <= 71:
        # SQL 60 ve 61 kurulumları bildirim dosyasını numaralı adla kaydetti.
        notification_path = bootstrap_demo.NOTIFICATIONS_SQL
        notification_sql = notification_path.read_bytes()
        engine = pg_sessions.kw["bind"]
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as connection:
            connection.exec_driver_sql(notification_sql.decode("utf-8"))
        notification_name = (
            f"{old_step + 1}_order_customer_notifications.sql" if numbered_notification_file else notification_path.name
        )
        old_hashes[notification_name] = hashlib.sha256(notification_sql).hexdigest()
    queued_delivery = None
    with pg_sessions() as session:
        if bootstrap_demo.NOTIFICATION_DELIVERY_SQL in old_files:
            appointment = session.get(Appointment, data["appointments"][0])
            customer_id = session.get(Order, appointment.order_id).customer_id
            session.add(UserNotificationChannel(user_id=customer_id, channel="sms", destination="5550000000"))
            session.flush()
            notice = UserNotification(
                user_id=customer_id, notification_type="system", title="Yükseltme kontrolü", message="Test kaydı",
            )
            session.add(notice)
            session.flush()
            delivery = session.scalars(
                select(NotificationDelivery).where(NotificationDelivery.notification_id == notice.id),
            ).one()
            queued_delivery = (delivery.id, delivery.delivery_key)
        task_id = TransportTaskService.create_task(session, data["owner"], task_data(data)).id
        before_users = session.execute(select(User.id, User.phone_number).order_by(User.id)).all()
        before_orders = session.execute(select(Order.id, Order.status).order_by(Order.id)).all()
        session.execute(text("CREATE TABLE demo_schema_state (filename TEXT PRIMARY KEY, sha256 TEXT NOT NULL)"))
        session.execute(text("INSERT INTO demo_schema_state (filename, sha256) VALUES (:name, :digest)"), [
            {"name": name, "digest": digest} for name, digest in old_hashes.items()
        ])
        session.commit()

    # Yalnızca testin benzersiz veritabanını kullan. Üretim/demoya giriş koruması
    # ayrı testlerde sınanır; gerçek seed'in global engine'ine erişme.
    monkeypatch.setattr(bootstrap_demo, "DATABASE_URL", pg_sessions.kw["bind"].url.render_as_string(hide_password=False))
    calls = []
    monkeypatch.setattr(bootstrap_demo, "require_demo_database", lambda: calls.append("guard"))
    monkeypatch.setattr(bootstrap_demo, "seed_demo", lambda: calls.append("seed"))
    bootstrap_demo.bootstrap()

    with pg_sessions() as session:
        installed = dict(session.execute(text("SELECT filename, sha256 FROM demo_schema_state")).all())
        assert len(installed) == len(schema_files) + numbered_notification_file
        assert {name: installed[name] for name in old_hashes} == old_hashes
        assert session.scalar(text("SELECT to_regclass('public.quality_control_records')")) == "quality_control_records"
        assert session.scalar(text("SELECT to_regclass('public.delivery_confirmations')")) == "delivery_confirmations"
        assert session.scalar(text("SELECT to_regclass('public.notification_templates')")) == "notification_templates"
        for table in (
            "vendor_review_replies", "vendor_review_moderation", "vendor_review_reports",
            "user_notification_channels", "notification_deliveries", "notification_delivery_attempts",
            "system_parameters", "vendor_review_ratings", "vendor_review_photos", "vendor_review_responses",
            "vendor_review_moderation_events", "carpet_maintenance_reminders",
        ):
            assert session.scalar(text("SELECT to_regclass(:table)"), {"table": f"public.{table}"}) == table
        assert session.scalar(text(
            "SELECT count(*) FROM information_schema.columns WHERE table_name = 'quote_decisions'"
            " AND column_name = 'campaign_redemption_id'"
        )) == 1
        assert session.scalar(text(
            "SELECT count(*) FROM pg_trigger WHERE tgname = 'orders_notify_customer'"
        )) == 1
        assert session.scalar(text(
            "SELECT count(*) FROM pg_trigger WHERE tgname IN "
            "('appointments_notify_customer', 'transport_tasks_notify_customer')"
        )) == 2
        if queued_delivery is not None:
            delivery_id, delivery_key = queued_delivery
            delivery = session.get(NotificationDelivery, delivery_id)
            assert delivery.delivery_key == delivery_key and delivery.status == "pending"
        assert session.execute(select(User.id, User.phone_number).order_by(User.id)).all() == before_users
        assert session.execute(select(Order.id, Order.status).order_by(Order.id)).all() == before_orders
        assert session.get(TransportTask, task_id).status == "assigned"
        assert session.get(Appointment, data["appointments"][0]).status == "confirmed"
        initial_history = ["assigned"] if old_step >= 43 else []
        assert [row.new_status for row in TransportTaskService.task_history(
            session, data["owner"], task_id,
        )] == initial_history
        TransportTaskService.update_status(session, data["courier"], task_id, "in_progress")
        TransportTaskService.complete_pickup(session, data["courier"], task_id)

    bootstrap_demo.bootstrap()
    assert calls == ["guard", "seed", "guard", "seed"]
    with pg_sessions() as session:
        assert dict(session.execute(text("SELECT filename, sha256 FROM demo_schema_state")).all()) == installed
        assert session.get(TransportTask, task_id).status == "completed"
        appointment = session.get(Appointment, data["appointments"][0])
        assert appointment.status == "completed"
        order_id = appointment.order_id
        assert session.get(Order, order_id).status == "picked_up"
        assert [row.new_status for row in TransportTaskService.task_history(
            session, data["owner"], task_id,
        )] == initial_history + ["in_progress", "completed"]
        session.execute(text("UPDATE demo_schema_state SET sha256 = 'mismatch' WHERE filename = :name"),
                        {"name": "44_transport_task_history_view.sql"})
        session.commit()
    with pytest.raises(RuntimeError, match="Kurulu ilk kurulum SQL'i değişmiş"):
        bootstrap_demo.bootstrap()
    assert calls[-1] == "guard"  # Değişmiş kurulumda seed çalıştırılmaz.
    with pg_sessions() as session:
        assert session.get(TransportTask, task_id).status == "completed"
        assert session.get(Order, order_id).status == "picked_up"
