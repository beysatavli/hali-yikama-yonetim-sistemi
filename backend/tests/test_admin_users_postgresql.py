from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import select

from app.models.admin_audit_log import AdminAuditLog
from app.models.role import Role
from app.models.user import User
from app.models.vendor_staff import VendorStaffRole
from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


PATH = "/api/admin/users"


def test_admin_user_directory_filters_accounts_and_reads_summary(admin, pg_booking, pg_client, pg_sessions):
    _, token = admin
    customer_id = pg_booking["customer"]
    with pg_sessions() as session:
        customer = session.get(User, customer_id)
        customer.full_name = "IŞIL ÖZ"
        customer.email = "Isil%filter@example.test"
        removed = User(
            full_name="Silinmiş Hesap", phone_number=uuid4().hex[:20], password_hash="unused",
            deleted_at=datetime.now(timezone.utc), is_active=False,
        )
        inactive = User(
            full_name="Pasif Hesap", phone_number=uuid4().hex[:20], password_hash="unused",
            email="other-filter@example.test", is_active=False,
            roles=[session.scalar(select(Role).where(Role.code == "customer"))],
        )
        session.add_all([inactive, removed])
        session.flush()
        inactive_id, removed_id = inactive.id, removed.id
        session.commit()

    response = pg_client.get(PATH, headers=token, params={"q": " FILTER@ ", "role": "customer", "limit": 1})
    page = checked(response)
    assert response.headers["Cache-Control"] == "no-store"
    assert page["items"][0]["id"] == inactive_id and page["has_more"]
    assert {"code": "courier", "name": "Kurye"} in page["role_options"]
    last = checked(pg_client.get(PATH, headers=token, params={"q": "filter@", "limit": 1, "offset": 1}))
    assert last["items"] == [{
        "id": customer_id, "full_name": "IŞIL ÖZ", "email": "Isil%filter@example.test",
        "is_active": True, "roles": ["customer"], "order_count": 2,
    }]
    assert not last["has_more"]
    for filters, expected_id in [
        ({"q": "ışıl öz", "is_active": True}, customer_id),
        ({"q": "%"}, customer_id),
        ({"role": "customer", "is_active": False}, inactive_id),
    ]:
        items = checked(pg_client.get(PATH, headers=token, params=filters))["items"]
        assert [item["id"] for item in items] == [expected_id]
    response = pg_client.get(f"{PATH}/{customer_id}", headers=token)
    summary = checked(response)
    assert response.headers["Cache-Control"] == "no-store"
    assert set(summary) == set(last["items"][0]) | {"created_at", "phone_number"}
    assert summary["order_count"] == 2 and summary["phone_number"]
    assert pg_client.get(f"{PATH}/{removed_id}", headers=token).status_code == 404
    assert not any(row["id"] == removed_id for row in checked(pg_client.get("/api/users/", headers=token)))
    for params in ({"is_active": "unknown"}, {"limit": 101}, {"offset": -1}, {"q": "\x00"}):
        assert pg_client.get(PATH, headers=token, params=params).status_code == 422
    assert pg_client.patch(f"{PATH}/{customer_id}", headers=token, json={"is_active": False}).status_code == 405


def test_admin_user_directory_checks_current_admin_and_active_staff_roles(admin, pg_booking, pg_client, pg_sessions):
    admin_id, token = admin
    courier_id = pg_booking["courier"]
    profile = f"{PATH}/{courier_id}"
    for path in (PATH, profile, "/api/users/"):
        assert pg_client.get(path).status_code == 401
        assert pg_client.get(path, headers=headers(courier_id, "courier")).status_code == 403
        assert pg_client.get(path, headers=headers(courier_id, "admin")).status_code == 403

    with pg_sessions() as session:
        session.get(User, courier_id).full_name = "Kullanıcı Yönetimi Kurye Testi"
        session.commit()
    filters = {"role": "courier", "q": "Kullanıcı Yönetimi Kurye Testi"}
    assert [row["id"] for row in checked(pg_client.get(PATH, headers=token, params=filters))["items"]] == [courier_id]
    assert checked(pg_client.get(profile, headers=token))["roles"] == ["courier"]
    with pg_sessions() as session:
        staff_role = session.scalar(select(VendorStaffRole).where(VendorStaffRole.staff_id == pg_booking["staff"]))
        staff_role.revoked_at = datetime.now(timezone.utc)
        staff_role.revoked_by = pg_booking["owner"]
        session.commit()
    assert checked(pg_client.get(PATH, headers=token, params=filters))["items"] == []
    assert checked(pg_client.get(profile, headers=token))["roles"] == []

    with pg_sessions() as session:
        session.get(User, admin_id).is_active = False
        session.commit()
    for path in (PATH, profile, "/api/users/"):
        assert pg_client.get(path, headers=token).status_code == 403


def test_only_super_admin_can_change_account_roles_and_old_tokens_lose_access(admin, pg_booking, pg_client, pg_sessions):
    _, admin_token = admin
    customer_id = pg_booking["customer"]
    role_path = f"{PATH}/{customer_id}/roles"
    revoked = {"assigned": False, "reason": "Test yetkisi kaldırıldı."}
    with pg_sessions.begin() as session:
        operator = User(full_name="Üst Yönetici Testi", phone_number=uuid4().hex[:20], password_hash="unused")
        operator.roles.append(session.scalar(select(Role).where(Role.code == "super_admin")))
        session.add(operator)
        session.flush()
        operator_id = operator.id
    super_token = headers(operator_id, "super_admin")
    assert pg_client.put(role_path + "/customer", headers=admin_token, json=revoked).status_code == 403
    assert pg_client.put(role_path + "/courier", headers=super_token, json=revoked).status_code == 422
    assert pg_client.put(role_path + "/super_admin", headers=super_token, json=revoked).status_code == 422
    customer_token = headers(customer_id, "customer")
    orders = f"/api/orders/customer/{customer_id}"
    assert pg_client.get(orders, headers=customer_token).status_code == 200
    for _ in range(2):
        assert pg_client.put(role_path + "/customer", headers=super_token, json=revoked).status_code == 204
    assert pg_client.get(orders, headers=customer_token).status_code == 403
    assert checked(pg_client.get(f"{PATH}/{customer_id}", headers=admin_token))["roles"] == []
    granted = {"assigned": True, "reason": "Platform desteği görevi."}
    assert pg_client.put(role_path + "/admin", headers=super_token, json=granted).status_code == 204
    promoted_token = headers(customer_id, "admin")
    assert pg_client.get(PATH, headers=promoted_token).status_code == 200
    assert pg_client.put(role_path + "/admin", headers=super_token, json=revoked).status_code == 204
    assert pg_client.get(PATH, headers=promoted_token).status_code == 403
    with pg_sessions() as session:
        entries = session.scalars(select(AdminAuditLog).where(
            AdminAuditLog.actor_user_id == operator_id, AdminAuditLog.resource_id == customer_id,
        ).order_by(AdminAuditLog.id)).all()
        assert [(row.action_type, row.details["role"]) for row in entries] == [
            ("user_role_revoked", "customer"), ("user_role_assigned", "admin"), ("user_role_revoked", "admin"),
        ]
