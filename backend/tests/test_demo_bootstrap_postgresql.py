"""Demo kurulumunu mevcut verileri koruyarak SQL 01–40'tan 01–44'e yükseltir."""

import hashlib
from pathlib import Path

import pytest
from sqlalchemy import select, text

from app.models.appointment import Appointment
from app.models.order import Order
from app.models.transport_task import TransportTask
from app.models.user import User
from app.scripts import bootstrap_demo
from app.services.transport_task_service import TransportTaskService
from test_transport_postgresql import pg_logistics, pg_sessions, task_data  # noqa: F401


@pytest.mark.parametrize("pg_sessions", [40], indirect=True)
def test_demo_upgrade_preserves_records_and_skips_installed_steps(pg_sessions, pg_logistics, monkeypatch):
    data = pg_logistics
    sql_root = Path(__file__).resolve().parents[2] / "database"
    old_files = sorted(path for path in sql_root.glob("[0-9][0-9]_*.sql") if int(path.name[:2]) <= 40)
    old_hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in old_files}
    with pg_sessions() as session:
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
        assert len(installed) == 44
        assert {name: installed[name] for name in old_hashes} == old_hashes
        assert session.execute(select(User.id, User.phone_number).order_by(User.id)).all() == before_users
        assert session.execute(select(Order.id, Order.status).order_by(Order.id)).all() == before_orders
        assert session.get(TransportTask, task_id).status == "assigned"
        assert session.get(Appointment, data["appointments"][0]).status == "confirmed"
        # SQL 43 öncesine geriye dönük sahte ilk kayıt eklenmez.
        assert TransportTaskService.task_history(session, data["owner"], task_id) == []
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
        assert [(row.old_status, row.new_status) for row in TransportTaskService.task_history(session, data["owner"], task_id)] == [
            ("assigned", "in_progress"), ("in_progress", "completed"),
        ]
        session.execute(text("UPDATE demo_schema_state SET sha256 = 'mismatch' WHERE filename = :name"),
                        {"name": "44_transport_task_history_view.sql"})
        session.commit()
    with pytest.raises(RuntimeError, match="Kurulu ilk kurulum SQL'i değişmiş"):
        bootstrap_demo.bootstrap()
    assert calls[-1] == "guard"  # Değişmiş kurulumda seed çalıştırılmaz.
    with pg_sessions() as session:
        assert session.get(TransportTask, task_id).status == "completed"
        assert session.get(Order, order_id).status == "picked_up"
