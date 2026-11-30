from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select

from app.models.admin_audit_log import AdminAuditLog
from app.models.order import Order
from app.models.user import User
from app.models.vendor import Vendor
from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


PATH = "/api/admin/overview"


def test_admin_overview_counts_visible_records_and_current_pending_applications(admin, pg_booking, pg_client, pg_sessions):
    admin_id, token = admin
    assert pg_client.get(PATH).status_code == 401
    assert pg_client.get(PATH, headers=headers(pg_booking["customer"], "customer")).status_code == 403
    assert pg_client.get(PATH, headers=headers(pg_booking["owner"], "vendor_owner")).status_code == 403

    with pg_sessions() as session:
        bidder = User(full_name="Başvuru Sahibi", phone_number=uuid4().hex[:20], password_hash="unused")
        inactive = User(full_name="Pasif Kullanıcı", phone_number=uuid4().hex[:20], password_hash="unused", is_active=False)
        removed = User(full_name="Silinmiş Kullanıcı", phone_number=uuid4().hex[:20], password_hash="unused",
                       is_active=False, deleted_at=datetime.now(timezone.utc))
        session.add_all([bidder, inactive, removed])
        session.flush()
        pending = Vendor(owner_user_id=bidder.id, company_name="Bekleyen Firma", phone_number="5550000000", status="pending")
        deleted_vendor = Vendor(owner_user_id=removed.id, company_name="Silinmiş Firma", phone_number="5550000001",
                                status="inactive", deleted_at=datetime.now(timezone.utc))
        session.add_all([pending, deleted_vendor])
        session.get(Order, pg_booking["orders"][0]).status = "cancelled"
        session.flush()
        pending_id = pending.id
        session.commit()

    response = pg_client.get(PATH, headers=token)
    assert response.headers["Cache-Control"] == "no-store"
    counts = checked(response)
    assert counts == {"total_vendors": 2, "total_users": 6, "total_orders": 2, "pending_vendor_applications": 1}

    checked(pg_client.patch(f"/api/vendors/{pending_id}/review", headers=token, json={"status": "approved"}))
    assert checked(pg_client.get(PATH, headers=token)) == counts | {"pending_vendor_applications": 0}

    with pg_sessions() as session:
        session.get(User, admin_id).is_active = False
        session.commit()
    assert pg_client.get(PATH, headers=token).status_code == 403


def test_admin_suspends_and_reactivates_approved_vendor_once_per_transition(admin, pg_booking, pg_client, pg_sessions):
    admin_id, token = admin
    vendor_id = pg_booking["vendor"]
    public_path = f"/api/vendors/{vendor_id}"
    path = public_path + "/status"
    suspend = {"status": "suspended", "reason": "  Belgeleri yeniden doğrulayın.  "}
    assert pg_client.patch(path, headers=headers(pg_booking["owner"], "vendor_owner"), json=suspend).status_code == 403
    assert pg_client.patch(path, headers=token, json=suspend | {"reason": " "}).status_code == 422
    assert pg_client.get(public_path).status_code == 200
    for _ in range(2):
        assert checked(pg_client.patch(path, headers=token, json=suspend))["status"] == "suspended"
    assert pg_client.get(public_path).status_code == 404
    restore = {"status": "approved", "reason": "Belgeler doğrulandı."}
    assert checked(pg_client.patch(path, headers=token, json=restore))["status"] == "approved"
    assert pg_client.get(public_path).status_code == 200
    with pg_sessions() as session:
        entries = session.scalars(select(AdminAuditLog).where(
            AdminAuditLog.resource_type == "vendor", AdminAuditLog.resource_id == vendor_id,
            AdminAuditLog.action_type == "vendor_operating_status_changed",
        ).order_by(AdminAuditLog.id)).all()
        assert [entry.actor_user_id for entry in entries] == [admin_id, admin_id]
        assert [entry.details for entry in entries] == [
            {"previous_status": "approved", "status": "suspended", "reason": "Belgeleri yeniden doğrulayın."},
            {"previous_status": "suspended", "status": "approved", "reason": "Belgeler doğrulandı."},
        ]
