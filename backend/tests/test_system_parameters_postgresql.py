from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from decimal import Decimal
from threading import Barrier
from uuid import UUID

from sqlalchemy import select

from app.models.admin_audit_log import AdminAuditLog
from app.models.appointment import Appointment
from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked, facility  # noqa: F401
from test_order_estimates_postgresql import checkout, counts, preview, submit  # noqa: F401
from test_payments_postgresql import apply, begin, bind, decide_quote, provider_result
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers
from test_vendor_discovery_postgresql import discovery  # noqa: F401


PATH = "/api/admin/system-parameters"
PLATFORM = "/api/platform/settings"
EDIT_PLATFORM = PATH + "/effective/platform"


def test_system_parameters_are_admin_only_typed_and_audited(admin, pg_client, pg_booking):
    admin_id, token = admin
    customer_id = pg_booking["customer"]
    customer = headers(customer_id, "customer")
    stale_admin = headers(customer_id, "admin")
    key = "general.demo_limits"
    url = f"{PATH}/{key}"
    body = {
        "parameter_value": {"days": [1, 2], "enabled": False},
        "value_type": "json",
        "category": "demo",
        "description": "Demo limitleri",
    }
    assert pg_client.get(PATH).status_code == 401
    assert pg_client.get(url, headers=customer).status_code == 403
    assert pg_client.put(url, headers=stale_admin, json=body).status_code == 403
    assert pg_client.get(url, headers=token).status_code == 404
    assert pg_client.put(f"{PATH}/BAD", headers=token, json=body).status_code == 422

    for data in (
        {"parameter_value": True, "value_type": "number"},
        {"parameter_value": 5, "value_type": "boolean"},
        {"parameter_value": None, "value_type": "string"},
        {"parameter_value": {"nested": ["\x00"]}, "value_type": "json"},
        {"parameter_value": "x" * (16 * 1024), "value_type": "string"},
        body | {"updated_by": customer_id},
        body | {"is_active": "false"},
    ):
        assert pg_client.put(url, headers=token, json=data).status_code == 422

    response = pg_client.put(url, headers=token, json=body)
    created = checked(response)
    assert response.headers["Cache-Control"] == "private, no-store"
    assert created["parameter_key"] == key and created["updated_by"] == admin_id and created["is_active"]
    assert created["parameter_value"] == body["parameter_value"]
    assert checked(pg_client.get(url, headers=token)) == created
    assert checked(pg_client.put(url, headers=token, json=body)) == created

    disabled = checked(pg_client.put(url, headers=token, json=body | {"is_active": False}))
    assert disabled["id"] == created["id"] and not disabled["is_active"]
    assert disabled["updated_at"] != created["updated_at"]
    assert checked(pg_client.get(PATH, headers=token, params={"is_active": True, "category": "demo"})) == {
        "items": [], "has_more": False,
    }
    assert checked(pg_client.get(PATH, headers=token, params={"is_active": False, "category": "demo"})) == {
        "items": [disabled], "has_more": False,
    }
    changed = checked(pg_client.put(url, headers=token, json=body | {"parameter_value": None}))
    assert changed["id"] == created["id"] and changed["parameter_value"] is None
    second = checked(pg_client.put(f"{PATH}/general.demo_name", headers=token, json={
        "parameter_value": "Sunum", "value_type": "string", "category": "demo",
    }))
    page = checked(pg_client.get(PATH, headers=token, params={"limit": 1, "category": "demo"}))
    assert page == {"items": [changed], "has_more": True}
    page_two = checked(pg_client.get(PATH, headers=token, params={"limit": 1, "offset": 1, "category": "demo"}))
    assert page_two == {"items": [second], "has_more": False}

    logs = checked(pg_client.get("/api/admin/audit-logs", headers=token, params={
        "resource_type": "system_parameter", "resource_id": created["id"],
    }))["items"]
    assert [entry["action_type"] for entry in logs] == [
        "system_parameter_updated", "system_parameter_updated", "system_parameter_created",
    ]
    assert all(entry["actor_user_id"] == admin_id for entry in logs)
    assert logs[0]["details"]["old_value"] == body["parameter_value"]
    assert logs[0]["details"]["new_value"] is None


def test_concurrent_system_parameter_retries_share_one_audited_write(admin, pg_client, pg_sessions):
    _, token = admin
    url = f"{PATH}/general.concurrent_retry"
    barrier = Barrier(2)

    def save():
        barrier.wait(timeout=10)
        return checked(pg_client.put(url, headers=token, json={"parameter_value": 2, "value_type": "number"}))

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = [pool.submit(save) for _ in range(2)]
        first_result = first.result(timeout=10)
        assert second.result(timeout=10) == first_result

    with pg_sessions() as session:
        logs = session.scalars(select(AdminAuditLog).where(
            AdminAuditLog.resource_type == "system_parameter", AdminAuditLog.resource_id == first_result["id"],
        )).all()
        assert [log.action_type for log in logs] == ["system_parameter_created"]


def test_platform_settings_expose_only_known_values_and_keep_audit_history(admin, pg_booking, pg_client):
    admin_id, admin_token = admin
    customer = headers(pg_booking["customer"], "customer")
    defaults = checked(pg_client.get(PLATFORM))
    assert defaults == {
        "platform_name": "Halı Yıkama", "support_email": "", "support_phone": "",
        "maintenance_mode": False, "minimum_order_amount": "0",
    }
    assert pg_client.patch(EDIT_PLATFORM, json={"platform_name": "Yeni ad"}).status_code == 401
    assert pg_client.patch(EDIT_PLATFORM, headers=customer, json={"platform_name": "Yeni ad"}).status_code == 403
    assert pg_client.patch(EDIT_PLATFORM, headers=admin_token, json={}).status_code == 422
    assert pg_client.patch(EDIT_PLATFORM, headers=admin_token, json={
        "platform_name": "Yeni ad", "support_email": "geçersiz",
    }).status_code == 422
    assert checked(pg_client.get(PLATFORM)) == defaults
    assert pg_client.put(PATH + "/platform.maintenance_mode", headers=admin_token, json={
        "parameter_value": "yes", "value_type": "string",
    }).status_code == 422
    assert pg_client.put(PATH + "/pricing.minimum_order_amount", headers=admin_token, json={
        "parameter_value": -1, "value_type": "number",
    }).status_code == 422
    checked(pg_client.put(PATH + "/general.operator_notes", headers=admin_token, json={
        "parameter_value": "Yönetici notu", "value_type": "string",
    }))
    name_url = PATH + "/platform.name"
    checked(pg_client.put(name_url, headers=admin_token, json={
        "parameter_value": "Önceki ad", "value_type": "string", "description": "Marka görünümü",
    }))
    changes = {"platform_name": "Yeni Halı", "support_email": "destek@example.test", "support_phone": "+90 555 000 00 00"}
    saved = checked(pg_client.patch(EDIT_PLATFORM, headers=admin_token, json=changes))
    assert saved == defaults | changes
    assert checked(pg_client.patch(EDIT_PLATFORM, headers=admin_token, json=changes)) == saved
    assert checked(pg_client.get(PLATFORM)) == saved
    name = checked(pg_client.get(name_url, headers=admin_token))
    assert name["description"] == "Marka görünümü"
    logs = checked(pg_client.get("/api/admin/audit-logs", headers=admin_token, params={
        "resource_type": "system_parameter", "resource_id": name["id"],
    }))["items"]
    assert [entry["details"]["new_value"] for entry in logs] == ["Yeni Halı", "Önceki ad"]
    assert all(entry["actor_user_id"] == admin_id for entry in logs)

    checked(pg_client.put(name_url, headers=admin_token, json={
        "parameter_value": "Yeni Halı", "value_type": "string", "is_active": False,
    }))
    assert checked(pg_client.get(PLATFORM))["platform_name"] == defaults["platform_name"]


def test_maintenance_and_minimum_apply_to_new_order_entry_points(admin, checkout, pg_client, pg_sessions):
    _, token = admin
    data = checkout
    customer = headers(data["customer"], "customer")
    with pg_sessions() as db:
        existing_order = db.get(Appointment, data["appointments"][0]).order_id
    legacy = deepcopy(data["body"])
    legacy.pop("pickup_district_id")
    legacy.pop("delivery_district_id")
    estimate = preview(pg_client, data)
    baseline = counts(pg_sessions)

    checked(pg_client.patch(EDIT_PLATFORM, headers=token, json={"maintenance_mode": True}))
    assert checked(pg_client.get(PLATFORM))["maintenance_mode"] is True
    assert pg_client.post("/api/orders/", headers=customer, json=legacy).status_code == 503
    assert submit(pg_client, data, token=estimate["preview_token"]).status_code == 503
    assert checked(pg_client.get(f"/api/orders/{existing_order}", headers=customer))["id"] == existing_order
    assert preview(pg_client, data)["total_amount"] == estimate["total_amount"]
    assert counts(pg_sessions) == baseline

    checked(pg_client.patch(EDIT_PLATFORM, headers=token, json={
        "maintenance_mode": False, "minimum_order_amount": "350.00",
    }))
    assert submit(pg_client, data, token=estimate["preview_token"]).status_code == 409
    assert pg_client.post("/api/orders/", headers=customer, json=legacy).status_code == 409
    new_preview = preview(pg_client, data)
    assert new_preview["total_amount"] == "330.00"
    assert new_preview["platform_minimum_order_amount"] == "350.00" and new_preview["below_platform_minimum"] is True
    assert {"below_platform_minimum"} <= {warning["code"] for warning in new_preview["warnings"]}
    denied = submit(pg_client, data, token=new_preview["preview_token"])
    assert denied.status_code == 409 and "350.00" in denied.json()["detail"]
    assert counts(pg_sessions) == baseline

    checked(pg_client.patch(EDIT_PLATFORM, headers=token, json={"minimum_order_amount": "330.00"}))
    allowed = preview(pg_client, data)
    assert allowed["below_platform_minimum"] is False
    checked(submit(pg_client, data, token=allowed["preview_token"]), 201)
    checked(pg_client.patch(EDIT_PLATFORM, headers=token, json={"minimum_order_amount": 0}))


def test_admin_commission_change_is_audited_and_preserves_existing_finance_record(admin, facility, pg_sessions, pg_client):
    admin_id, admin_token = admin
    vendor_id = facility["vendor"]
    owner = headers(facility["owner"], "vendor_owner")
    path = f"/api/admin/finance/vendors/{vendor_id}/commission-rate"
    body = {"commission_rate": "12.35"}
    assert pg_client.patch(path, headers=owner, json=body).status_code == 403
    assert pg_client.patch(path, headers=admin_token, json={"commission_rate": "100.01"}).status_code == 422
    response = pg_client.patch(path, headers=admin_token, json=body)
    saved = checked(response)
    assert saved == {"vendor_id": vendor_id, "commission_rate": "12.35"}
    assert checked(pg_client.patch(path, headers=admin_token, json=body)) == saved
    decide_quote(pg_client, facility)
    apply(pg_sessions, provider_result(bind(pg_sessions, begin(pg_sessions, facility))))
    checked(pg_client.patch(path, headers=admin_token, json={"commission_rate": "20"}))
    commissions = checked(pg_client.get("/api/admin/finance/commissions", headers=admin_token,
                                        params={"vendor_id": vendor_id}))
    commission, = commissions["items"]
    assert Decimal(commission["commission_rate"]) == Decimal("12.35")
    logs = checked(pg_client.get("/api/admin/audit-logs", headers=admin_token, params={
        "resource_type": "vendor", "resource_id": vendor_id, "action_type": "vendor_commission_rate_updated",
    }))["items"]
    assert len(logs) == 2
    assert logs[-1]["actor_user_id"] == admin_id
    assert UUID(logs[-1]["request_id"]) == UUID(response.headers["X-Request-ID"])
