from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.models.carpet import Carpet
from app.models.carpet_maintenance_reminder import CarpetMaintenanceReminder
from app.models.customer_feedback import UserNotification
from app.models.role import Role
from app.models.user import User
from app.services.carpet_maintenance_reminder_service import emit_due_reminders
from app.services.report_calendar import REPORT_TIMEZONE
from test_appointments_postgresql import pg_booking, pg_client, race  # noqa: F401
from test_facility_quotes_postgresql import checked
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


def create_carpet(client, customer, name):
    return checked(client.post("/api/carpets/", headers=customer, json={"name": name}), 201)["id"]


def reminder_path(carpet_id):
    return f"/api/carpets/{carpet_id}/maintenance-reminder"


def reminder_rows(session, customer_id):
    return session.scalars(select(UserNotification).where(
        UserNotification.user_id == customer_id, UserNotification.title == "Halı bakım hatırlatması",
    )).all()


def test_customer_can_set_read_and_pause_only_own_reminder(pg_booking, pg_sessions, pg_client):
    customer_id = pg_booking["customer"]
    customer = headers(customer_id, "customer")
    carpet_id = create_carpet(pg_client, customer, "Salon")
    path = reminder_path(carpet_id)
    assert checked(pg_client.get(path, headers=customer)) is None
    assert pg_client.get(path).status_code == 401
    with pg_sessions.begin() as session:
        other = User(full_name="Başka Müşteri", phone_number=uuid4().hex[:20], password_hash="unused")
        other.roles.append(session.scalar(select(Role).where(Role.code == "customer")))
        session.add(other)
        session.flush()
        other_id = other.id

    outside = headers(other_id, "customer")
    assert pg_client.get(path, headers=outside).status_code == 404
    assert pg_client.put(path, headers=outside, json={"interval_months": 6}).status_code == 404
    assert pg_client.delete(path, headers=outside).status_code == 404
    assert pg_client.get(path, headers=headers(pg_booking["owner"], "vendor_owner")).status_code == 403

    for body in (
        {"interval_months": 0}, {"interval_months": "6"}, {"interval_months": 61},
        {"interval_months": 6, "next_reminder_at": "2040-01-01T10:00:00"},
        {"interval_months": 6, "next_reminder_at": (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()},
        {"interval_months": 6, "customer_id": other_id},
    ):
        assert pg_client.put(path, headers=customer, json=body).status_code == 422

    saved = pg_client.put(path, headers=customer, json={"interval_months": 6})
    reminder = checked(saved)
    assert saved.headers["cache-control"] == "private, no-store"
    assert reminder["interval_months"] == 6 and reminder["is_active"]
    assert reminder["last_notification_id"] is None
    assert checked(pg_client.put(path, headers=customer, json={"interval_months": 6})) == reminder
    assert checked(pg_client.get(path, headers=customer)) == reminder

    for _ in range(2):
        assert pg_client.delete(path, headers=customer).status_code == 204
    assert not checked(pg_client.get(path, headers=customer))["is_active"]
    rescheduled = checked(pg_client.put(path, headers=customer, json={"interval_months": 3}))
    assert rescheduled["id"] == reminder["id"]
    assert rescheduled["interval_months"] == 3 and rescheduled["is_active"]
    assert pg_client.delete(path, headers=customer).status_code == 204


def test_worker_sends_one_notification_with_concurrent_runs_and_skips_missed_cycles(
    pg_booking, pg_sessions, pg_client,
):
    customer_id = pg_booking["customer"]
    customer = headers(customer_id, "customer")
    carpet_id = create_carpet(pg_client, customer, "Koridor")
    path = reminder_path(carpet_id)
    due = datetime(2040, 1, 31, 10, tzinfo=REPORT_TIMEZONE)
    run_at = datetime(2040, 4, 15, 11, tzinfo=REPORT_TIMEZONE)
    checked(pg_client.put(path, headers=customer, json={
        "interval_months": 1, "next_reminder_at": due.isoformat(),
    }))

    def run(session):
        return emit_due_reminders(session, limit=10, now=run_at)

    processed = []

    def record_count(session):
        processed.append(run(session))

    assert race(pg_sessions, [record_count, record_count]) == ["ok", "ok"]
    assert sorted(processed) == [0, 1]
    with pg_sessions() as session:
        assert run(session) == 0
        notice, = reminder_rows(session, customer_id)
        assert "Koridor" in notice.message
        notice_id = notice.id

    reminder = checked(pg_client.get(path, headers=customer))
    assert reminder["last_notification_id"] == notice_id
    assert datetime.fromisoformat(reminder["next_reminder_at"]) == datetime(2040, 4, 30, 10, tzinfo=REPORT_TIMEZONE)
    unread = checked(pg_client.get("/api/notifications?unread=true", headers=customer))["items"]
    assert any(row["id"] == notice_id and row["notification_type"] == "system" for row in unread)
    assert pg_client.delete(path, headers=customer).status_code == 204


@pytest.mark.parametrize("inactive", ["paused", "archived", "account"])
def test_disabled_reminders_and_carpets_do_not_send(pg_booking, pg_sessions, pg_client, inactive):
    customer_id = pg_booking["customer"]
    customer = headers(customer_id, "customer")
    carpet_id = create_carpet(pg_client, customer, "Yün Halı")
    path = reminder_path(carpet_id)
    plan = checked(pg_client.put(path, headers=customer, json={"interval_months": 1}))
    if inactive == "paused":
        assert pg_client.delete(path, headers=customer).status_code == 204
    elif inactive == "archived":
        checked(pg_client.patch(f"/api/carpets/{carpet_id}/active", headers=customer, json={"is_active": False}))
        assert pg_client.put(path, headers=customer, json={"interval_months": 2}).status_code == 409
        assert checked(pg_client.get(path, headers=customer))["is_active"]
    else:
        with pg_sessions.begin() as session:
            session.get(User, customer_id).is_active = False

    with pg_sessions() as session:
        run_at = datetime.fromisoformat(plan["next_reminder_at"]) + timedelta(days=1)
        assert emit_due_reminders(session, limit=10, now=run_at) == 0
        assert reminder_rows(session, customer_id) == []
        assert session.get(CarpetMaintenanceReminder, plan["id"]).last_notification_id is None
        assert session.get(Carpet, carpet_id).customer_id == customer_id
