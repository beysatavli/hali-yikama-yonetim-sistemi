from datetime import datetime

from sqlalchemy import func, select

from app.models.customer_feedback import UserNotification
from app.models.user import User
from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked
from test_payments_postgresql import in_parallel
from test_transport_postgresql import pg_sessions  # noqa: F401
from test_transport_tasks import headers


PATH = "/api/admin/notification-templates"


def template_data(**changes):
    return {
        "template_key": "order_ready", "notification_type": "order_status", "channel": "in_app",
        "title_template": "Merhaba $ad", "body_template": "Sipariş ${siparis} hazır.",
        **changes,
    }


def test_can_manage_and_filter_templates_with_live_admin(
    admin, pg_client, pg_sessions,
):
    admin_id, token = admin
    body = template_data()
    for method in (pg_client.get, lambda path, **kwargs: pg_client.post(path, json=body, **kwargs)):
        assert method(PATH).status_code == 401
        assert method(PATH, headers=headers(admin_id, "customer")).status_code == 403

    response = pg_client.post(PATH, headers=token, json=body)
    first = checked(response, 201)
    assert response.headers["cache-control"] == "private, no-store"
    assert first["locale"] == "tr-TR" and first["is_active"] is True
    path = f"{PATH}/{first['id']}"
    assert checked(pg_client.get(path, headers=token)) == first
    duplicate = pg_client.post(PATH, headers=token, json=body)
    assert duplicate.status_code == 409 and "bir bildirim şablonu zaten var" in duplicate.json()["detail"]
    sms = checked(pg_client.post(PATH, headers=token, json=template_data(channel="sms", title_template=None)), 201)
    foreign = checked(pg_client.post(PATH, headers=token, json=template_data(
        locale="en-US", title_template="Hello $ad", body_template="Order ${siparis} is ready.",
    )), 201)

    listing = {"template_key": "order_ready", "limit": 2}
    page = checked(pg_client.get(PATH, headers=token, params=listing))
    assert page == {"items": [foreign, sms], "has_more": True}
    second_page = checked(pg_client.get(PATH, headers=token, params=listing | {"offset": 2}))
    assert second_page == {"items": [first], "has_more": False}
    assert checked(pg_client.get(PATH, headers=token, params={
        "channel": "sms", "locale": "tr-TR", "notification_type": "order_status",
    })) == {"items": [sms], "has_more": False}

    private_reference = "internal-template-reference"
    updated_body = template_data(locale="tr-TR", title_template="Selam $ad", provider_template_reference=private_reference)
    update = pg_client.put(path, headers=token, json=updated_body)
    revised = checked(update)
    assert revised["title_template"] == "Selam $ad"
    assert datetime.fromisoformat(revised["updated_at"]) > datetime.fromisoformat(first["updated_at"])
    retry = pg_client.put(path, headers=token, json=updated_body)
    assert checked(retry) == revised
    assert pg_client.put(path, headers=token, json=updated_body | {"locale": "en-US"}).status_code == 409
    assert checked(pg_client.get(path, headers=token)) == revised
    deactivate = pg_client.patch(f"{path}/status", headers=token, json={"is_active": False})
    inactive = checked(deactivate)
    assert inactive["is_active"] is False
    assert checked(pg_client.get(PATH, headers=token, params={"is_active": False})) == {
        "items": [inactive], "has_more": False,
    }
    assert checked(pg_client.put(path, headers=token, json=updated_body)) == inactive
    assert pg_client.get(f"{PATH}/{2**63 - 1}", headers=token).status_code == 404

    audit = checked(pg_client.get("/api/admin/audit-logs", headers=token, params={
        "resource_id": first["id"], "resource_type": "notification_template",
    }))["items"]
    assert [row["request_id"] for row in audit] == [
        deactivate.headers["x-request-id"], update.headers["x-request-id"], response.headers["x-request-id"],
    ]
    assert audit[0]["details"] == {"changed_fields": ["is_active"], "is_active": False}
    assert all(private_reference not in str(row) for row in audit)
    with pg_sessions() as session:
        actor = session.get(User, admin_id)
        actor.roles.clear()
        session.commit()
    assert pg_client.get(path, headers=token).status_code == 403
    assert pg_client.patch(f"{path}/status", headers=token, json={"is_active": True}).status_code == 403


def test_preview_is_literal_and_does_not_queue_a_notification(admin, pg_client, pg_sessions):
    _, token = admin
    for changes in [
        {"template_key": "INVALID"}, {"locale": "tr-tr"}, {"channel": "unsupported"},
        {"notification_type": "unknown"}, {"body_template": "   "}, {"title_template": None},
        {"body_template": "${user.password}"}, {"provider_template_reference": "    "},
    ]:
        assert pg_client.post(PATH, headers=token, json=template_data(**changes)).status_code == 422
    with pg_sessions() as session:
        notification_count = session.scalar(select(func.count()).select_from(UserNotification))
    body = template_data(
        template_key="preview_test", body_template="\nSipariş ${siparis} hazır. Tutar $$25.\n",
    )
    created = checked(pg_client.post(PATH, headers=token, json=body), 201)
    preview = f"{PATH}/{created['id']}/preview"
    assert pg_client.post(preview, json={"variables": {}}).status_code == 401
    missing = pg_client.post(preview, headers=token, json={"variables": {"ad": "Deniz"}})
    assert missing.status_code == 422 and missing.json()["detail"] == "Eksik değişkenler: siparis"
    payload = {"variables": {"ad": "Deniz", "siparis": "$ad <9>"}}
    assert checked(pg_client.post(preview, headers=token, json=payload)) == {
        "title": "Merhaba Deniz", "body": "\nSipariş $ad <9> hazır. Tutar $25.\n",
    }
    huge = checked(pg_client.post(PATH, headers=token, json=template_data(
        template_key="oversized_preview", body_template="$ad " * 500,
    )), 201)
    limited = pg_client.post(f"{PATH}/{huge['id']}/preview", headers=token, json={"variables": {"ad": "x" * 500}})
    assert limited.status_code == 422 and "64.000" in limited.json()["detail"]
    with pg_sessions() as session:
        assert session.scalar(select(func.count()).select_from(UserNotification)) == notification_count


def test_concurrent_creation_keeps_a_single_template_and_audit_record(admin, pg_client):
    admin_id, token = admin
    data = template_data(template_key="concurrent_template", channel="email")
    results = in_parallel(lambda: pg_client.post(PATH, headers=token, json=data))
    assert sorted(response.status_code for response in results) == [201, 409]
    page = checked(pg_client.get(PATH, headers=token, params={"template_key": data["template_key"]}))
    assert len(page["items"]) == 1 and not page["has_more"]
    audit = checked(pg_client.get("/api/admin/audit-logs", headers=token, params={
        "actor_user_id": admin_id, "resource_id": page["items"][0]["id"], "resource_type": "notification_template",
    }))
    assert [row["action_type"] for row in audit["items"]] == ["notification_template_created"]
