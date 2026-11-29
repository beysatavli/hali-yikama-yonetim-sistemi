from dataclasses import dataclass
from datetime import timedelta
from typing import Literal
from uuid import UUID, uuid4

import httpx
from pydantic import BaseModel, ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, sessionmaker

from app.models.customer_feedback import UserNotification
from app.models.notification_delivery import NotificationDelivery, UserNotificationChannel
from app.models.user import User
from app.services.notification_template_service import render_message


MAX_SEND_ATTEMPTS = 6
MAX_RECEIPT_ATTEMPTS = 48
RECEIPT_INTERVAL = timedelta(minutes=15)
LEASE_DURATION = timedelta(minutes=2)


class RecipientChanged(Exception):
    pass


class RelayReceipt(BaseModel):
    status: Literal["accepted", "delivered", "failed"]


@dataclass(frozen=True)
class RelayResult:
    status: Literal["accepted", "delivered", "failed", "retry"]
    error_code: str | None = None


class NotificationRelay:
    def __init__(self, client: httpx.Client):
        self.client = client

    def exchange(self, key: UUID, message: dict[str, str | None] | None) -> RelayResult:
        path = f"deliveries/{key}"
        try:
            response = self.client.get(path) if message is None else self.client.put(path, json=message)
        except httpx.RequestError:
            return RelayResult("retry", "relay_unavailable")
        if (response.status_code in {408, 429} or response.status_code >= 500
                or (message is None and response.status_code == 404)):
            return RelayResult("retry", "relay_unavailable")
        if not response.is_success:
            return RelayResult("failed", "relay_rejected")
        try:
            receipt = RelayReceipt.model_validate_json(response.content)
        except ValidationError:
            return RelayResult("retry", "relay_invalid_response")
        if receipt.status == "failed":
            return RelayResult("failed", "delivery_failed")
        return RelayResult(receipt.status)


def delivery_message(db: Session, row: NotificationDelivery) -> dict[str, str | None]:
    notice = db.get(UserNotification, row.notification_id)
    user = db.get(User, notice.user_id)
    settings = db.get(UserNotificationChannel, (notice.user_id, row.channel))
    if (settings is None or not settings.destination or settings.revision != row.channel_revision
            or not user.is_active or user.deleted_at is not None):
        raise RecipientChanged
    if ((row.channel == "email" and settings.destination != user.email)
            or (row.channel == "sms" and settings.destination != user.phone_number)):
        raise RecipientChanged

    title = notice.title if row.channel != "sms" else None
    body = notice.message if row.channel != "sms" else f"{notice.title}\n{notice.message}"
    if row.body_template is not None:
        rendered = render_message(row.title_template, row.body_template, {
            "title": notice.title, "message": notice.message,
            "order_id": str(notice.order_id) if notice.order_id is not None else "",
        })
        title = rendered.title.strip() if rendered.title is not None else None
        body = rendered.body
    if not body.strip() or (row.channel != "sms" and not title):
        raise ValueError("Bildirim şablonu boş bir mesaj oluşturdu.")
    return {
        "channel": row.channel, "destination": settings.destination, "title": title, "body": body,
        "template_reference": row.provider_template_reference,
    }


def clear_lease(row: NotificationDelivery) -> None:
    row.lease_token = None
    row.lease_until = None


def stop_delivery(row: NotificationDelivery, error_code: str, *, cancelled: bool = False) -> None:
    row.status = "cancelled" if cancelled else "failed"
    row.error_code = error_code
    clear_lease(row)


def process_next_delivery(sessions: sessionmaker[Session], relay: NotificationRelay) -> bool:
    with sessions.begin() as db:
        now = db.scalar(select(func.clock_timestamp()))
        row = db.scalar(select(NotificationDelivery).where(
            NotificationDelivery.status.in_(("pending", "submitted")),
            NotificationDelivery.next_attempt_at <= now,
            or_(NotificationDelivery.lease_until.is_(None), NotificationDelivery.lease_until <= now),
        ).order_by(NotificationDelivery.next_attempt_at, NotificationDelivery.id).limit(1).with_for_update(skip_locked=True))
        if row is None:
            return False

        polling = row.status == "submitted"
        if polling and row.receipt_attempts >= MAX_RECEIPT_ATTEMPTS:
            stop_delivery(row, "receipt_timeout")
            return True
        if not polling and row.send_attempts >= MAX_SEND_ATTEMPTS:
            stop_delivery(row, "retry_exhausted")
            return True

        message = None
        if polling:
            row.receipt_attempts += 1
        else:
            try:
                message = delivery_message(db, row)
            except RecipientChanged:
                stop_delivery(row, "recipient_changed", cancelled=True)
                return True
            except ValueError:
                stop_delivery(row, "template_invalid")
                return True
            row.send_attempts += 1
        row_id, key, token = row.id, row.delivery_key, uuid4()
        row.lease_token = token
        row.lease_until = now + LEASE_DURATION

    # Relay calls run without a database transaction. The durable key survives retries and expired leases.
    result = relay.exchange(key, message)
    with sessions.begin() as db:
        row = db.get(NotificationDelivery, row_id, with_for_update=True)
        if row.lease_token != token:
            return True
        now = db.scalar(select(func.clock_timestamp()))
        clear_lease(row)
        row.error_code = result.error_code
        if result.status == "failed":
            row.status = "failed"
        elif result.status == "delivered":
            row.status = "delivered"
            row.submitted_at = row.submitted_at or now
            row.delivered_at = now
        elif polling or result.status == "accepted":
            row.status = "submitted"
            row.submitted_at = row.submitted_at or now
            if row.receipt_attempts >= MAX_RECEIPT_ATTEMPTS:
                stop_delivery(row, "receipt_timeout")
            else:
                row.next_attempt_at = now + RECEIPT_INTERVAL
        elif row.send_attempts >= MAX_SEND_ATTEMPTS:
            stop_delivery(row, "retry_exhausted")
        else:
            row.next_attempt_at = now + timedelta(seconds=30 * 2 ** (row.send_attempts - 1))
    return True
