from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.appointment_access import require_active_customer
from app.models.carpet import Carpet
from app.models.carpet_maintenance_reminder import CarpetMaintenanceReminder
from app.models.customer_feedback import UserNotification
from app.models.role import Role
from app.models.user import User
from app.schemas.carpet_maintenance_reminder import MaintenanceReminderWrite
from app.services.report_calendar import REPORT_TIMEZONE, add_calendar_months


def owned_carpet(session: Session, customer_id: int, carpet_id: int, *, lock: bool = False) -> Carpet:
    require_active_customer(session, customer_id)
    statement = select(Carpet).where(Carpet.id == carpet_id, Carpet.customer_id == customer_id)
    if lock:
        statement = statement.execution_options(populate_existing=True).with_for_update()
    carpet = session.scalar(statement)
    if carpet is None:
        raise LookupError("Halı bulunamadı.")
    return carpet


def reminder_for_carpet(session: Session, carpet_id: int) -> CarpetMaintenanceReminder | None:
    return session.scalar(select(CarpetMaintenanceReminder).where(CarpetMaintenanceReminder.carpet_id == carpet_id))


def get_reminder(session: Session, customer_id: int, carpet_id: int) -> CarpetMaintenanceReminder | None:
    owned_carpet(session, customer_id, carpet_id)
    return reminder_for_carpet(session, carpet_id)


def save_reminder(
    session: Session, customer_id: int, carpet_id: int, data: MaintenanceReminderWrite,
) -> CarpetMaintenanceReminder:
    carpet = owned_carpet(session, customer_id, carpet_id, lock=True)
    if not carpet.is_active:
        raise ValueError("Arşivlenmiş halıya hatırlatma eklenemez.")
    reminder = reminder_for_carpet(session, carpet.id)
    if reminder is None:
        reminder = CarpetMaintenanceReminder(carpet_id=carpet.id, customer_id=customer_id)
        session.add(reminder)
    elif reminder.is_active and reminder.interval_months == data.interval_months and (
        data.next_reminder_at is None or reminder.next_reminder_at == data.next_reminder_at
    ):
        return reminder

    now = datetime.now(REPORT_TIMEZONE)
    reminder.interval_months = data.interval_months
    reminder.next_reminder_at = data.next_reminder_at or add_calendar_months(now, data.interval_months)
    reminder.is_active = True
    session.commit()
    session.refresh(reminder)
    return reminder


def pause_reminder(session: Session, customer_id: int, carpet_id: int) -> None:
    owned_carpet(session, customer_id, carpet_id, lock=True)
    reminder = reminder_for_carpet(session, carpet_id)
    if reminder is not None and reminder.is_active:
        reminder.is_active = False
        session.commit()


def advance_schedule(due: datetime, interval: int, now: datetime) -> datetime:
    local_due = due.astimezone(REPORT_TIMEZONE)
    local_now = now.astimezone(REPORT_TIMEZONE)
    months_elapsed = (local_now.year - local_due.year) * 12 + local_now.month - local_due.month
    periods = max(1, months_elapsed // interval)
    next_due = add_calendar_months(local_due, periods * interval)
    if next_due <= local_now:
        next_due = add_calendar_months(local_due, (periods + 1) * interval)
    return next_due


def emit_due_reminders(session: Session, *, limit: int, now: datetime | None = None) -> int:
    run_at = now if now is not None else datetime.now(timezone.utc)
    due = session.execute(
        select(CarpetMaintenanceReminder, Carpet.name)
        .join(Carpet, (Carpet.id == CarpetMaintenanceReminder.carpet_id)
              & (Carpet.customer_id == CarpetMaintenanceReminder.customer_id))
        .join(User, User.id == CarpetMaintenanceReminder.customer_id)
        .where(
            CarpetMaintenanceReminder.is_active.is_(True),
            CarpetMaintenanceReminder.next_reminder_at <= run_at,
            Carpet.is_active.is_(True),
            User.is_active.is_(True),
            User.deleted_at.is_(None),
            User.roles.any(Role.code == "customer"),
        )
        .order_by(CarpetMaintenanceReminder.next_reminder_at, CarpetMaintenanceReminder.id)
        .limit(limit)
        .with_for_update(of=(Carpet, CarpetMaintenanceReminder), skip_locked=True)
    ).all()
    for reminder, carpet_name in due:
        notice = UserNotification(
            user_id=reminder.customer_id,
            notification_type="system",
            title="Halı bakım hatırlatması",
            message=f"“{carpet_name}” halınız için bakım ve yıkama zamanı geldi.",
        )
        session.add(notice)
        session.flush()
        reminder.last_notification_id = notice.id
        reminder.next_reminder_at = advance_schedule(reminder.next_reminder_at, reminder.interval_months, run_at)
    session.commit()
    return len(due)
