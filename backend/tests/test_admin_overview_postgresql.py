from datetime import datetime, timezone
from uuid import uuid4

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
