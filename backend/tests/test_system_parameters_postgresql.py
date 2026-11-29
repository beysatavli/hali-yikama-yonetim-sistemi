from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import select

from app.models.admin_audit_log import AdminAuditLog
from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


PATH = "/api/admin/system-parameters"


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
