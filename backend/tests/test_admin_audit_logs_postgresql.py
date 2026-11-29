from datetime import datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.exc import DBAPIError

from app.models.admin_audit_log import AdminAuditLog
from app.models.user import User
from app.models.vendor_document import VendorDocument
from app.services import vendor_document_service
from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_campaigns_postgresql import campaign_body
from test_facility_quotes_postgresql import checked
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers
from test_vendor_documents_postgresql import documents_store, draft_vendor, submit  # noqa: F401


PATH = "/api/admin/audit-logs"


def test_audit_log_filters_pages_and_checks_live_admin(pg_client, pg_sessions, admin):
    admin_id, token = admin
    timestamp = datetime.fromisoformat("2026-11-22T10:00:00+03:00")
    with pg_sessions() as session:
        first = AdminAuditLog(
            actor_user_id=admin_id, action_type="manual_check", resource_type="vendor", resource_id=41,
            summary="İnceleme kaydı.", details={"checked": True}, occurred_at=timestamp - timedelta(days=1),
        )
        second = AdminAuditLog(
            actor_user_id=admin_id, action_type="manual_check", resource_type="vendor", resource_id=42,
            summary="İnceleme kaydı.", occurred_at=timestamp, request_id=uuid4(),
        )
        third = AdminAuditLog(
            actor_user_id=admin_id, action_type="manual_check", resource_type="vendor", resource_id=43,
            summary="İnceleme kaydı.", occurred_at=timestamp,
        )
        session.add_all([first, second, third])
        session.flush()
        log_ids = [first.id, second.id, third.id]
        request_id = str(second.request_id)
        session.commit()

    detail_path = f"{PATH}/{log_ids[1]}"
    for path in (PATH, detail_path):
        assert pg_client.get(path).status_code == 401
        assert pg_client.get(path, headers=headers(admin_id, "customer")).status_code == 403

    query = {"actor_user_id": admin_id, "action_type": "manual_check", "resource_type": "vendor", "limit": 2}
    response = pg_client.get(PATH, headers=token, params=query)
    assert response.headers["cache-control"] == "private, no-store"
    page = checked(response)
    assert [row["id"] for row in page["items"]] == log_ids[1:][::-1]
    assert page["has_more"]
    older = checked(pg_client.get(PATH, headers=token, params=query | {"offset": 2}))
    assert [row["id"] for row in older["items"]] == log_ids[:1]
    assert older["items"][0]["details"] == {"checked": True} and not older["has_more"]
    in_window = checked(pg_client.get(PATH, headers=token, params=query | {
        "occurred_from": timestamp.isoformat(),
        "occurred_before": (timestamp + timedelta(seconds=1)).isoformat(),
        "resource_id": 42,
        "request_id": request_id,
    }))
    assert in_window == {"items": [page["items"][1]], "has_more": False}
    before = checked(pg_client.get(PATH, headers=token, params=query | {"occurred_before": timestamp.isoformat()}))
    assert before == older
    detail = pg_client.get(detail_path, headers=token)
    assert checked(detail) == page["items"][1]
    assert detail.headers["cache-control"] == "private, no-store"
    assert pg_client.get(f"{PATH}/{2**63 - 1}", headers=token).status_code == 404
    for params in [
        {"limit": 101}, {"resource_id": 0}, {"action_type": "bad value"},
        {"occurred_from": "2026-11-22T00:00:00"},
        {"occurred_from": timestamp.isoformat(), "occurred_before": timestamp.isoformat()},
    ]:
        assert pg_client.get(PATH, headers=token, params=params).status_code == 422

    with pg_sessions() as session:
        user = session.get(User, admin_id)
        user.roles.clear()
        session.commit()
    for path in (PATH, detail_path):
        assert pg_client.get(path, headers=token).status_code == 403


def test_admin_actions_write_one_log_each_without_customer_text(
    pg_client, pg_sessions, admin, pg_booking, draft_vendor, documents_store,
):
    admin_id, token = admin
    vendor, owner = draft_vendor
    owner_token = headers(owner, "vendor_owner")
    customer_token = headers(pg_booking["customer"], "customer")
    campaign_path = "/api/admin/campaigns"
    secret = "Denetim kaydında görünmemesi gereken metin"
    assert pg_client.post("/api/vendors/me/submit", headers=owner_token).status_code == 200

    forged_request = str(uuid4())
    review = pg_client.patch(
        f"/api/vendors/{vendor}/review", headers={**token, "X-Request-ID": forged_request},
        json={"status": "rejected", "review_note": secret},
    )
    assert review.status_code == 200, review.text
    assert review.headers["x-request-id"] != forged_request

    document = checked(submit(pg_client, vendor, owner_token), 201)
    document_path = f"/api/admin/vendor-documents/{document['id']}/review"
    doc_body = {"status": "rejected", "review_note": secret}
    doc_review = pg_client.patch(document_path, headers=token, json=doc_body)
    assert doc_review.status_code == 200
    assert pg_client.patch(document_path, headers=token, json=doc_body).status_code == 200
    assert pg_client.patch(document_path, headers=token, json={"status": "approved"}).status_code == 409

    complaint = checked(pg_client.post(
        f"/api/orders/{pg_booking['orders'][0]}/complaints", headers=customer_token,
        json={"category": "other", "description": secret},
    ), 201)
    complaint_path = f"/api/admin/complaints/{complaint['id']}"
    complaint_body = {"status": "resolved", "resolution": secret}
    resolution = pg_client.patch(complaint_path, headers=token, json=complaint_body)
    assert resolution.status_code == 200
    assert pg_client.patch(complaint_path, headers=token, json=complaint_body).status_code == 200

    body = campaign_body()
    creation = pg_client.post(campaign_path, headers=token, json=body)
    campaign = checked(creation, 201)
    campaign_path += f"/{campaign['id']}"
    changed = body | {"name": secret}
    edition = pg_client.put(campaign_path, headers=token, json=changed)
    assert edition.status_code == 200
    assert pg_client.put(campaign_path, headers=token, json=changed).status_code == 200
    activated = pg_client.patch(f"{campaign_path}/status", headers=token, json={"status": "active"})
    assert activated.status_code == 200
    assert pg_client.patch(f"{campaign_path}/status", headers=token, json={"status": "active"}).status_code == 200
    vendor_campaign = pg_client.post(
        f"/api/vendors/{pg_booking['vendor']}/campaigns",
        headers=headers(pg_booking["owner"], "vendor_owner"), json=body,
    )
    assert vendor_campaign.status_code == 201

    result = pg_client.get(PATH, headers=token, params={"actor_user_id": admin_id})
    rows = checked(result)["items"]
    expected = [
        (review, "vendor_application_reviewed", "vendor", vendor),
        (doc_review, "vendor_document_reviewed", "vendor_document", document["id"]),
        (resolution, "complaint_status_changed", "customer_complaint", complaint["id"]),
        (creation, "campaign_created", "campaign", campaign["id"]),
        (edition, "campaign_updated", "campaign", campaign["id"]),
        (activated, "campaign_status_changed", "campaign", campaign["id"]),
    ]
    assert len(rows) == len(expected) and secret not in result.text
    for row, (response, action, resource, resource_id) in zip(reversed(rows), expected, strict=True):
        assert UUID(row["request_id"]) == UUID(response.headers["x-request-id"])
        assert (row["action_type"], row["resource_type"], row["resource_id"]) == (action, resource, resource_id)
    assert rows[0]["details"]["previous_status"] == "draft"
    assert rows[1]["details"]["changed_fields"] == ["name"]
    assert rows[-2]["details"] == {"vendor_id": vendor, "previous_status": "pending", "status": "rejected"}


def test_sql_protects_history_and_audit_failure_rolls_back_review(
    pg_client, pg_sessions, admin, draft_vendor, documents_store, monkeypatch,
):
    admin_id, token = admin
    vendor, owner = draft_vendor
    document = checked(submit(pg_client, vendor, headers(owner, "vendor_owner")), 201)
    path = f"/api/admin/vendor-documents/{document['id']}/review"
    original_record = vendor_document_service.record_admin_action

    def fail_write(session, **data):
        original_record(session, **(data | {"summary": ""}))

    with monkeypatch.context() as patch:
        patch.setattr(vendor_document_service, "record_admin_action", fail_write)
        assert pg_client.patch(path, headers=token, json={"status": "approved"}).status_code == 409
    with pg_sessions() as session:
        assert session.get(VendorDocument, document["id"]).status == "pending"
        assert session.scalar(select(AdminAuditLog).where(AdminAuditLog.actor_user_id == admin_id)) is None

    assert pg_client.patch(path, headers=token, json={"status": "approved"}).status_code == 200
    with pg_sessions() as session:
        entry = session.scalar(select(AdminAuditLog).where(AdminAuditLog.actor_user_id == admin_id))
        entry.summary = "Düzenlenmiş kayıt"
        with pytest.raises(DBAPIError, match="değiştirilemez veya silinemez"):
            session.commit()
        session.rollback()
        session.delete(entry)
        with pytest.raises(DBAPIError, match="değiştirilemez veya silinemez"):
            session.commit()
