import json
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import select, update

from app.models.customer_feedback import UserNotification
from app.models.notification_delivery import NotificationDelivery
from app.models.order import Order
from app.models.user import User
from app.services.notification_delivery_service import MAX_SEND_ATTEMPTS, NotificationRelay, process_next_delivery
from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


CHANNELS = "/api/notifications/channels"
DELIVERIES = "/api/admin/notification-deliveries"


def make_notice(sessions, user_id):
    with sessions.begin() as db:
        notice = UserNotification(
            user_id=user_id, notification_type="system", title="Bilgi", message="Yeni bir işlem kaydedildi.",
        )
        db.add(notice)
        db.flush()
        return notice.id


def make_due(sessions, notice_id, *, expire_lease=False):
    yesterday = datetime.now(timezone.utc) - timedelta(days=1)
    values = {"next_attempt_at": yesterday}
    if expire_lease:
        values["lease_until"] = yesterday
    with sessions.begin() as db:
        db.execute(update(NotificationDelivery).where(
            NotificationDelivery.notification_id == notice_id,
            NotificationDelivery.status.in_(("pending", "submitted")),
        ).values(**values))


def test_order_event_dispatch_retry_and_delivery_receipts(admin, pg_booking, pg_client, pg_sessions):
    _, manager = admin
    customer_id = pg_booking["customer"]
    customer = headers(customer_id, "customer")
    order_id = pg_booking["orders"][0]
    email = f"{uuid4().hex}@example.test"
    with pg_sessions.begin() as db:
        user = db.get(User, customer_id)
        user.email = email
        phone = user.phone_number
    historic = make_notice(pg_sessions, customer_id)
    assert pg_client.get(CHANNELS).status_code == 401
    assert {row["enabled"] for row in checked(pg_client.get(CHANNELS, headers=customer))} == {False}
    push_token = f"device-{uuid4().hex}"
    assert pg_client.put(f"{CHANNELS}/push", headers=customer, json={"enabled": True}).status_code == 422
    assert pg_client.put(f"{CHANNELS}/sms", headers=customer, json={
        "enabled": True, "device_token": push_token,
    }).status_code == 422
    for channel in ("email", "sms", "push"):
        body = {"enabled": True, "device_token": push_token} if channel == "push" else {"enabled": True}
        assert checked(pg_client.put(f"{CHANNELS}/{channel}", headers=customer, json=body)) == {
            "channel": channel, "enabled": True,
        }
    other = headers(pg_booking["owner"], "vendor_owner")
    assert pg_client.put(f"{CHANNELS}/push", headers=other, json={
        "enabled": True, "device_token": push_token,
    }).status_code == 409
    assert {row["enabled"] for row in checked(pg_client.get(CHANNELS, headers=customer))} == {True}
    template = checked(pg_client.post("/api/admin/notification-templates", headers=manager, json={
        "template_key": "order_status", "notification_type": "order_status", "channel": "email",
        "title_template": "Sipariş | $title", "body_template": "İşlem #$order_id",
        "provider_template_reference": "test-order-email",
    }), 201)

    with pg_sessions.begin() as db:
        db.get(Order, order_id).status = "picked_up"
        db.flush()
        notice = db.scalars(select(UserNotification).where(
            UserNotification.order_id == order_id,
            UserNotification.notification_type == "order_status",
            UserNotification.title == "Halılar teslim alındı",
        )).one()
        notice_id, title = notice.id, notice.title
    checked(pg_client.patch(f"/api/admin/notification-templates/{template['id']}/status",
                            headers=manager, json={"is_active": False}))
    assert pg_client.get(DELIVERIES, headers=customer).status_code == 403
    assert checked(pg_client.get(DELIVERIES, headers=manager, params={
        "notification_id": historic,
    }))["items"] == []

    def delivery_rows():
        page = checked(pg_client.get(DELIVERIES, headers=manager, params={"notification_id": notice_id}))
        return {row["channel"]: row for row in page["items"]}

    pending = delivery_rows()
    assert {row["status"] for row in pending.values()} == {"pending"}
    requests = []

    def handler(request: httpx.Request):
        assert request.headers["Authorization"] == "Bearer relay-test-token"
        key = request.url.path.rsplit("/", 1)[-1]
        channel = next(channel for channel, row in pending.items() if row["delivery_key"] == key)
        payload = json.loads(request.content) if request.method == "PUT" else None
        requests.append((channel, request.method, key, payload))
        if channel == "email" and request.method == "PUT":
            assert payload == {"channel": "email", "destination": email, "title": f"Sipariş | {title}",
                               "body": f"İşlem #{order_id}", "template_reference": "test-order-email"}
            return httpx.Response(200, json={"status": "accepted"})
        if channel == "sms":
            assert payload["destination"] == phone and title in payload["body"]
            if sum(row[0] == "sms" for row in requests) == 1:
                raise httpx.ReadTimeout("provider did not respond", request=request)
        if channel == "push":
            assert payload["destination"] == push_token
        return httpx.Response(200, json={"status": "delivered"})

    with httpx.Client(base_url="https://relay.example.test/v1", transport=httpx.MockTransport(handler),
                      headers={"Authorization": "Bearer relay-test-token"}) as client:
        relay = NotificationRelay(client)
        for _ in range(3):
            assert process_next_delivery(pg_sessions, relay)
        assert not process_next_delivery(pg_sessions, relay)
        attempted = delivery_rows()
        assert attempted["email"]["status"] == "submitted" and attempted["email"]["delivered_at"] is None
        assert attempted["sms"]["status"] == "pending" and attempted["sms"]["error_code"] == "relay_unavailable"
        assert attempted["push"]["status"] == "delivered"
        make_due(pg_sessions, notice_id)
        assert process_next_delivery(pg_sessions, relay)
        assert process_next_delivery(pg_sessions, relay)
        assert not process_next_delivery(pg_sessions, relay)

    delivered = delivery_rows()
    assert {row["status"] for row in delivered.values()} == {"delivered"}
    assert delivered["email"]["receipt_attempts"] == 1 and delivered["sms"]["send_attempts"] == 2
    assert all(row["submitted_at"] and row["delivered_at"] and row["error_code"] is None for row in delivered.values())
    email_put, email_get = [request for request in requests if request[0] == "email"]
    assert email_put[1] == "PUT" and email_get[1] == "GET" and email_put[2] == email_get[2]
    first_sms, second_sms = [request for request in requests if request[0] == "sms"]
    assert first_sms == second_sms
    assert email not in str(delivered) and push_token not in str(delivered)


def test_expired_worker_reuses_key_and_opt_out_stops_queued_messages(admin, pg_booking, pg_client, pg_sessions):
    _, manager = admin
    user_id = pg_booking["customer"]
    customer = headers(user_id, "customer")
    path = f"{CHANNELS}/sms"
    checked(pg_client.put(path, headers=customer, json={"enabled": True}))
    first_notice = make_notice(pg_sessions, user_id)
    sent = []

    def handler(request: httpx.Request):
        sent.append(request.url.path)
        if len(sent) == 1:
            raise RuntimeError("simulate worker interruption after remote submission")
        return httpx.Response(200, json={"status": "delivered"})

    with httpx.Client(base_url="https://relay.example.test", transport=httpx.MockTransport(handler)) as client:
        relay = NotificationRelay(client)
        with pytest.raises(RuntimeError, match="simulate worker interruption"):
            process_next_delivery(pg_sessions, relay)
        assert not process_next_delivery(pg_sessions, relay)
        make_due(pg_sessions, first_notice, expire_lease=True)
        assert process_next_delivery(pg_sessions, relay)
        assert len(sent) == 2 and sent[0] == sent[1]
        second_notice = make_notice(pg_sessions, user_id)
        checked(pg_client.put(path, headers=customer, json={"enabled": False}))
        checked(pg_client.put(path, headers=customer, json={"enabled": True}))
        assert process_next_delivery(pg_sessions, relay)
        assert len(sent) == 2

    for notice_id, status in ((first_notice, "delivered"), (second_notice, "cancelled")):
        delivery, = checked(pg_client.get(DELIVERIES, headers=manager, params={
            "notification_id": notice_id,
        }))["items"]
        assert delivery["status"] == status


def test_retry_exhaustion_is_terminal_and_keeps_one_delivery_key(admin, pg_booking, pg_client, pg_sessions):
    _, manager = admin
    user_id = pg_booking["customer"]
    customer = headers(user_id, "customer")
    checked(pg_client.put(f"{CHANNELS}/sms", headers=customer, json={"enabled": True}))
    notice_id = make_notice(pg_sessions, user_id)
    sent = []

    def handler(request: httpx.Request):
        sent.append(request.url.path)
        return httpx.Response(429)

    with httpx.Client(base_url="https://relay.example.test", transport=httpx.MockTransport(handler)) as client:
        relay = NotificationRelay(client)
        for _ in range(MAX_SEND_ATTEMPTS):
            make_due(pg_sessions, notice_id)
            assert process_next_delivery(pg_sessions, relay)
            assert not process_next_delivery(pg_sessions, relay)
        make_due(pg_sessions, notice_id)
        assert not process_next_delivery(pg_sessions, relay)
    delivery, = checked(pg_client.get(DELIVERIES, headers=manager, params={
        "notification_id": notice_id, "status": "failed",
    }))["items"]
    assert delivery["send_attempts"] == MAX_SEND_ATTEMPTS
    assert delivery["error_code"] == "retry_exhausted" and delivery["submitted_at"] is None
    assert len(sent) == MAX_SEND_ATTEMPTS and len(set(sent)) == 1
