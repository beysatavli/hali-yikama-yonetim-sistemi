from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select

from app.models.subscription import VendorSubscription
from app.models.user import User
from app.models.vendor_staff import VendorStaffRole
from app.services.vendor_subscription_service import billing_period_end
from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked
from test_order_estimates_postgresql import checkout, preview  # noqa: F401
from test_payments_postgresql import in_parallel
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers
from test_vendor_documents_postgresql import draft_vendor  # noqa: F401
from test_vendor_discovery_postgresql import discovery  # noqa: F401


PLANS = "/api/admin/subscription-plans"
ADMIN_SUBSCRIPTIONS = "/api/admin/vendor-subscriptions"


def plan_body(code, **values):
    return {"plan_code": code, "name": code.title(), "monthly_price": "0.00", **values}


def add_plan(client, token, code, **values):
    return checked(client.post(PLANS, headers=token, json=plan_body(code, **values)), 201)


def start(client, token, vendor, plan, interval="monthly"):
    return client.post(
        f"/api/vendors/{vendor}/subscriptions", headers=token, json={"plan_id": plan, "billing_interval": interval},
    )


def test_subscription_caps_both_order_writes_and_updates_discovery(admin, checkout, pg_client):
    _, admin_token = admin
    data = checkout
    vendor_path = f"/api/vendors/{data['vendor']}"
    usage_path = vendor_path + "/subscription-usage"
    owner = headers(data["owner"], "vendor_owner")
    customer = headers(data["customer"], "customer")
    before = checked(pg_client.get(usage_path, headers=owner))
    assert before["plan_name"] is None and before["max_monthly_orders"] is None
    assert pg_client.get(usage_path, headers=customer).status_code == 403
    limit = before["monthly_order_count"] + 1
    plan = add_plan(pg_client, admin_token, "basic_quota", max_monthly_orders=limit, sponsored_listing=True)
    subscription = checked(start(pg_client, owner, data["vendor"], plan["id"]), 201)
    assert checked(pg_client.get(vendor_path))["is_featured"] is True
    result = checked(pg_client.get("/api/vendors/search", params={"district_id": data["districts"][0]}))
    assert next(row for row in result["items"] if row["id"] == data["vendor"])["is_featured"] is True
    usage = checked(pg_client.get(usage_path, headers=owner))
    assert usage["plan_name"] == plan["name"] and usage["max_monthly_orders"] == limit

    body = data["body"]
    priced = {**body, "preview_token": preview(pg_client, data)["preview_token"]}
    direct = {key: value for key, value in body.items() if key not in {"pickup_district_id", "delivery_district_id"}}
    results = in_parallel(lambda: pg_client.post("/api/orders/with-estimate", headers=customer, json=priced))
    assert sorted(row.status_code for row in results) == [201, 409]
    assert pg_client.post("/api/orders/", headers=customer, json=direct).status_code == 409
    assert checked(pg_client.get(usage_path, headers=owner))["monthly_order_count"] == limit
    checked(pg_client.post(vendor_path + f"/subscriptions/{subscription['id']}/cancel",
                           headers=owner, json={"at_period_end": False}))
    assert checked(pg_client.get(vendor_path))["is_featured"] is False
    assert pg_client.post("/api/orders/", headers=customer, json=direct).status_code == 201


def test_subscription_caps_active_staff_add_and_reactivation(admin, pg_logistics, pg_sessions, pg_client):
    _, admin_token = admin
    vendor = pg_logistics["vendor"]
    owner = headers(pg_logistics["owner"], "vendor_owner")
    plan = add_plan(pg_client, admin_token, "staff_quota", max_staff_count=1)
    checked(start(pg_client, owner, vendor, plan["id"]), 201)
    with pg_sessions.begin() as session:
        candidate = User(full_name="Limit Test Personeli", phone_number=uuid4().hex[:20], password_hash="unused")
        session.add(candidate)
        session.flush()
        candidate_id = candidate.id
    path = f"/api/vendor-staff/vendor/{vendor}"
    data = {"user_id": candidate_id, "roles": ["operations_staff"]}
    assert pg_client.post(path, headers=owner, json=data).status_code == 409
    status_path = f"/api/vendor-staff/{pg_logistics['staff']}/status"
    checked(pg_client.patch(status_path, headers=owner, json={"status": "inactive"}))
    checked(pg_client.post(path, headers=owner, json=data), 201)
    assert pg_client.patch(status_path, headers=owner, json={"status": "active"}).status_code == 409
    usage = checked(pg_client.get(f"/api/vendors/{vendor}/subscription-usage", headers=owner))
    assert (usage["active_staff_count"], usage["max_staff_count"]) == (1, 1)


def test_plan_management_live_authority_and_vendor_catalog(admin, pg_logistics, pg_client, pg_sessions):
    admin_id, admin_token = admin
    vendor = pg_logistics["vendor"]
    owner = headers(pg_logistics["owner"], "vendor_owner")
    catalog = f"/api/vendors/{vendor}/subscription-plans"
    assert pg_client.get(PLANS).status_code == 401
    assert pg_client.get(PLANS, headers=owner).status_code == 403
    assert pg_client.get(ADMIN_SUBSCRIPTIONS, headers=owner).status_code == 403
    assert pg_client.get(catalog, headers=headers(admin_id, "vendor_owner")).status_code == 403

    for overrides in [
        {"monthly_price": None}, {"monthly_price": "-1"}, {"monthly_price": "1.123"},
        {"max_staff_count": 0}, {"trial_days": 32768}, {"annual_price": "NaN"}, {"description": " "},
    ]:
        invalid = pg_client.post(PLANS, headers=admin_token, json=plan_body("invalid", **overrides))
        assert invalid.status_code == 422
    body = plan_body("  YEARLY  ", name="Annual only", monthly_price=None, annual_price="320.00",
                     max_staff_count=5, max_monthly_orders=100, sponsored_listing=True)
    created = pg_client.post(PLANS, headers=admin_token, json=body)
    plan = checked(created, 201)
    path = f"{PLANS}/{plan['id']}"
    assert plan["plan_code"] == "yearly" and Decimal(plan["annual_price"]) == Decimal("320.00")
    assert plan["max_staff_count"] == 5 and plan["max_monthly_orders"] == 100 and plan["sponsored_listing"] is True
    assert created.headers["cache-control"] == "private, no-store"
    assert checked(pg_client.get(path, headers=admin_token)) == plan
    assert pg_client.post(PLANS, headers=admin_token, json=body | {"plan_code": "yearly"}).status_code == 409
    active_list = checked(pg_client.get(catalog, headers=owner))["items"]
    assert plan in active_list
    wrong_interval = start(pg_client, owner, vendor, plan["id"])
    assert wrong_interval.status_code == 409 and "sunulmuyor" in wrong_interval.json()["detail"]
    paid = start(pg_client, owner, vendor, plan["id"], "annual")
    assert paid.status_code == 409 and "ücretli" in paid.json()["detail"]
    assert checked(pg_client.get(f"/api/vendors/{vendor}/subscriptions", headers=owner))["items"] == []

    paused = pg_client.patch(f"{path}/status", headers=admin_token, json={"is_active": False})
    assert checked(paused)["is_active"] is False
    assert all(item["id"] != plan["id"] for item in checked(pg_client.get(catalog, headers=owner))["items"])
    assert start(pg_client, owner, vendor, plan["id"], "annual").status_code == 404
    audit = checked(pg_client.get("/api/admin/audit-logs", headers=admin_token, params={
        "resource_type": "subscription_plan", "resource_id": plan["id"],
    }))["items"]
    assert [event["request_id"] for event in audit] == [paused.headers["x-request-id"], created.headers["x-request-id"]]
    with pg_sessions() as session:
        user = session.get(User, admin_id)
        user.roles.clear()
        session.commit()
    assert pg_client.get(path, headers=admin_token).status_code == 403


def test_trial_retry_snapshot_and_cancellation_at_period_end(admin, pg_logistics, pg_client, pg_sessions, draft_vendor):
    _, admin_token = admin
    vendor, owner_id = pg_logistics["vendor"], pg_logistics["owner"]
    owner = headers(owner_id, "vendor_owner")
    outsider = headers(draft_vendor[1], "vendor_owner")
    manager = headers(pg_logistics["courier"], "vendor_manager")
    trial_plan = add_plan(pg_client, admin_token, "starter", monthly_price="120.00", trial_days=14)
    free_plan = add_plan(pg_client, admin_token, "free_after_trial")
    path = f"/api/vendors/{vendor}/subscriptions"
    assert pg_client.get(path, headers=outsider).status_code == 403
    assert pg_client.get(path, headers=manager).status_code == 403
    with pg_sessions() as session:
        session.add(VendorStaffRole(staff_id=pg_logistics["staff"], role_code="vendor_manager", assigned_by=owner_id))
        session.commit()
    assert checked(pg_client.get(path, headers=manager))["items"] == []
    assert start(pg_client, manager, vendor, trial_plan["id"]).status_code == 403

    responses = in_parallel(lambda: start(pg_client, owner, vendor, trial_plan["id"]))
    assert sorted(response.status_code for response in responses) == [200, 201]
    trial = responses[0].json()
    assert trial == responses[1].json() and trial["status"] == "trialing"
    assert trial["trial_ends_at"] == trial["current_period_ends_at"]
    assert datetime.fromisoformat(trial["trial_ends_at"]) - datetime.fromisoformat(trial["starts_at"]) == timedelta(days=14)
    assert trial["plan_name_snapshot"] == "Starter" and Decimal(trial["amount_per_period"]) == Decimal("120.00")
    assert trial["currency"] == "TRY"
    assert start(pg_client, owner, vendor, free_plan["id"]).status_code == 409

    changed = pg_client.put(f"{PLANS}/{trial_plan['id']}", headers=admin_token, json=plan_body(
        "starter", name="Revised tier", monthly_price="175.00", trial_days=30,
    ))
    assert checked(changed)["name"] == "Revised tier"
    assert checked(pg_client.get(path, headers=manager))["items"] == [trial]
    cancel_path = f"{path}/{trial['id']}/cancel"
    assert pg_client.post(cancel_path, headers=manager, json={}).status_code == 403
    scheduled = checked(pg_client.post(cancel_path, headers=owner, json={}))
    assert scheduled["status"] == "trialing" and scheduled["cancel_at_period_end"] is True
    assert scheduled["cancelled_at"] is None
    assert checked(pg_client.post(cancel_path, headers=owner, json={})) == scheduled

    ended = datetime.now(timezone.utc) - timedelta(days=1)
    with pg_sessions() as session:
        row = session.get(VendorSubscription, trial["id"])
        row.starts_at = row.current_period_starts_at = ended - timedelta(days=14)
        row.current_period_ends_at = row.trial_ends_at = ended
        session.commit()
    ended_page = checked(pg_client.get(path, headers=owner, params={"status": "cancelled"}))
    assert ended_page["items"][0]["id"] == trial["id"]
    assert datetime.fromisoformat(ended_page["items"][0]["cancelled_at"]) == ended
    assert start(pg_client, owner, vendor, trial_plan["id"]).status_code == 409
    active = checked(start(pg_client, owner, vendor, free_plan["id"]), 201)
    assert active["status"] == "active" and active["trial_ends_at"] is None
    assert Decimal(active["amount_per_period"]) == 0
    admin_page = checked(pg_client.get(ADMIN_SUBSCRIPTIONS, headers=admin_token, params={
        "vendor_id": vendor, "status": "active", "plan_id": free_plan["id"],
    }))
    assert admin_page == {"items": [active], "has_more": False}
    with pg_sessions() as session:
        stored = session.get(VendorSubscription, trial["id"])
        assert stored.status == "cancelled" and stored.cancelled_at == ended


def test_immediate_cancel_and_provider_rows_remain_read_only(admin, pg_logistics, pg_client, pg_sessions):
    _, admin_token = admin
    vendor, owner_id = pg_logistics["vendor"], pg_logistics["owner"]
    owner = headers(owner_id, "vendor_owner")
    path = f"/api/vendors/{vendor}/subscriptions"
    plan = add_plan(pg_client, admin_token, "recurring_free")
    first = checked(start(pg_client, owner, vendor, plan["id"]), 201)
    older_start = datetime.now(timezone.utc) - timedelta(days=35)
    with pg_sessions() as session:
        row = session.get(VendorSubscription, first["id"])
        row.starts_at = row.current_period_starts_at = older_start
        row.current_period_ends_at = older_start + timedelta(days=30)
        session.commit()
    rows = checked(pg_client.get(path, headers=owner, params={"status": "expired"}))["items"]
    assert [row["id"] for row in rows] == [first["id"]]
    next_period = checked(start(pg_client, owner, vendor, plan["id"]), 201)
    url = f"{path}/{next_period['id']}/cancel"
    ended = checked(pg_client.post(url, headers=owner, json={"at_period_end": False}))
    assert ended["status"] == "cancelled" and not ended["cancel_at_period_end"]
    assert ended["cancelled_at"] and checked(pg_client.post(url, headers=owner, json={})) == ended

    with pg_sessions() as session:
        row = VendorSubscription(
            vendor_id=vendor, plan_id=plan["id"], plan_code_snapshot=plan["plan_code"],
            plan_name_snapshot=plan["name"], billing_interval="monthly", amount_per_period=Decimal("45.00"),
            status="past_due", starts_at=older_start, current_period_starts_at=older_start,
            current_period_ends_at=older_start + timedelta(days=30), provider_subscription_reference="internal-reference",
        )
        session.add(row)
        session.flush()
        provider_id = row.id
        session.commit()
    response = pg_client.get(path, headers=owner, params={"status": "past_due"})
    provider = checked(response)["items"][0]
    assert provider["id"] == provider_id and provider["status"] == "past_due"
    assert "provider_subscription_reference" not in provider and "internal-reference" not in response.text
    assert pg_client.post(f"{path}/{provider_id}/cancel", headers=owner, json={}).status_code == 409
    with pg_sessions() as session:
        rows = session.scalars(select(VendorSubscription).where(
            VendorSubscription.vendor_id == vendor,
        ).order_by(VendorSubscription.id)).all()
        assert [row.status for row in rows] == ["expired", "cancelled", "past_due"]


def test_billing_period_end_clamps_calendar_boundaries():
    start_at = datetime(2024, 1, 31, 10, 30, tzinfo=timezone.utc)
    assert billing_period_end(start_at, "monthly") == datetime(2024, 2, 29, 10, 30, tzinfo=timezone.utc)
    start_at = datetime(2024, 2, 29, 10, 30, tzinfo=timezone.utc)
    assert billing_period_end(start_at, "annual") == datetime(2025, 2, 28, 10, 30, tzinfo=timezone.utc)
