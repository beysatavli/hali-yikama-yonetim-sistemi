from datetime import datetime, timedelta, timezone
from decimal import Decimal
from threading import Lock

import pytest
from sqlalchemy import MetaData, Table, func, select

from app.models.campaign import CampaignRedemption
from app.models.order import Order
from app.models.order_item import OrderItem
from app.services.order_policy_service import POLICY_VERSION
from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked, draft, facility, inspect, line, send  # noqa: F401
from test_order_estimates_postgresql import checkout, submit  # noqa: F401
from test_payments_postgresql import apply, begin, bind, decide_quote, in_parallel, provider_result
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers
from test_vendor_discovery_postgresql import discovery  # noqa: F401


def campaign_body(**overrides):
    now = datetime.now(timezone.utc)
    return {
        "campaign_type": "discount", "name": "Halı bakım kampanyası",
        "discount_type": "percentage", "discount_value": "10.00",
        "starts_at": (now - timedelta(minutes=3)).isoformat(),
        "ends_at": (now + timedelta(days=2)).isoformat(),
        **overrides,
    }


def create_active(client, base, actor, body):
    created = checked(client.post(base, headers=actor, json=body), 201)
    return checked(client.patch(f"{base}/{created['id']}/status", headers=actor, json={"status": "active"}))


def sent_final_quote(client, data):
    inspections = inspect(client, data)
    quote = draft(client, data)
    for inspection in inspections:
        checked(line(client, data, quote, inspection), 201)
    return checked(send(client, data, quote))


def test_campaign_acceptance_locks_net_amount_through_payment_retries(facility, pg_client, pg_sessions):
    data, client = facility, pg_client
    owner = headers(data["owner"], "vendor_owner")
    customer = headers(data["customer"], "customer")
    base = f"/api/vendors/{data['vendor']}/campaigns"
    campaign = create_active(client, base, owner, campaign_body(campaign_code="NET-QUOTE-25"))
    quote = sent_final_quote(client, data)
    decision = f"/api/quotes/{quote['id']}/decision"
    order = f"/api/orders/{data['order']}"
    redemption = order + "/campaign-redemption"
    choice = {"campaign_code": " net-quote-25 "}
    preview = checked(client.post(order + "/campaign-preview", headers=customer, json=choice))
    assert Decimal(preview["projected_total_amount"]) == Decimal("402.57")
    payload = {"decision": "accepted", "terms_version": POLICY_VERSION,
               "campaign": choice | {"expected_total_amount": preview["projected_total_amount"]}}
    stale = payload | {"campaign": choice | {"expected_total_amount": "402.58"}}
    assert client.post(decision, headers=customer, json=stale).status_code == 409
    assert checked(client.get(redemption, headers=customer)) is None
    assert checked(client.get(order, headers=customer))["status"] == "awaiting_price_approval"
    assert not checked(client.get(order + "/policies", headers=customer))["terms"]["accepted"]
    assert client.post(decision, headers=customer, json=payload | {"decision": "rejected"}).status_code == 422
    assert client.post(decision, headers=headers(data["owner"], "customer"), json=payload).status_code == 404

    accepted = checked(client.post(decision, headers=customer, json=payload))
    assert accepted["campaign_id"] == campaign["id"] and accepted["base_amount"] == 447.30
    assert accepted["campaign_discount_amount"] == 44.73
    assert accepted["total_amount"] == accepted["decision"]["total_amount"] == 402.57
    assert sum(Decimal(str(item["line_total"])) for item in accepted["items"]) == Decimal("447.30")
    first = checked(client.get(redemption, headers=customer))
    assert first["status"] == "reserved" and first["applied_at"] is None
    checked(client.patch(f"{base}/{campaign['id']}/status", headers=owner, json={"status": "paused"}))
    assert checked(client.post(decision, headers=customer, json=payload)) == accepted
    assert client.post(decision, headers=customer, json=stale).status_code == 409

    failed = bind(pg_sessions, begin(pg_sessions, data))
    assert failed.amount == Decimal("402.57")
    with pytest.raises(ValueError, match="eşleşmiyor"):
        apply(pg_sessions, provider_result(failed, amount=Decimal("447.30")))
    apply(pg_sessions, provider_result(failed, status="failed"))
    assert checked(client.get(redemption, headers=customer)) == first
    succeeding = bind(pg_sessions, begin(pg_sessions, data))
    assert succeeding.amount == failed.amount and succeeding.id != failed.id
    event = provider_result(succeeding)
    apply(pg_sessions, event)
    applied = checked(client.get(redemption, headers=customer))
    assert applied["status"] == "applied" and applied["applied_at"] is not None
    apply(pg_sessions, event)
    assert checked(client.get(redemption, headers=customer)) == applied
    assert checked(client.get(order, headers=customer))["status"] == "paid"
    assert Decimal(checked(client.get(order + "/payment", headers=customer))["amount"]) == Decimal("402.57")


def test_campaign_last_slot_is_reserved_once_under_concurrent_acceptances(facility, pg_client, pg_sessions):
    data, client = facility, pg_client
    other = data | {"order": data["orders"][1]}
    with pg_sessions() as session:
        order = session.get(Order, other["order"])
        order.status = "picked_up"
        copies = []
        for item_id in data["items"]:
            item = session.get(OrderItem, item_id)
            copies.append(OrderItem(
                order_id=order.id, customer_id=order.customer_id, carpet_id=item.carpet_id,
                declared_name=item.declared_name, declared_carpet_type_id=item.declared_carpet_type_id,
                declared_length_m=item.declared_length_m, declared_width_m=item.declared_width_m,
            ))
        session.add_all(copies)
        session.flush()
        other["items"] = [item.id for item in copies]
        session.commit()
    owner = headers(data["owner"], "vendor_owner")
    customer = headers(data["customer"], "customer")
    base = f"/api/vendors/{data['vendor']}/campaigns"
    campaign = create_active(client, base, owner, campaign_body(maximum_redemptions=1))
    zero = create_active(client, base, owner, campaign_body(discount_value="100.00"))
    quotes = [sent_final_quote(client, info) for info in (data, other)]
    target = f"/api/quotes/{quotes[0]['id']}/decision"
    zero_result = client.post(target, headers=customer, json={
        "decision": "accepted", "campaign": {"campaign_id": zero["id"], "expected_total_amount": "0.01"},
    })
    assert zero_result.status_code == 409

    pending_quotes = iter(quotes)
    lock = Lock()

    def accept_next():
        with lock:
            quote = next(pending_quotes)
        response = client.post(f"/api/quotes/{quote['id']}/decision", headers=customer, json={
            "decision": "accepted",
            "campaign": {"campaign_id": campaign["id"], "expected_total_amount": "402.57"},
        })
        return quote["order_id"], response

    results = in_parallel(accept_next)
    assert sorted(response.status_code for _, response in results) == [200, 409]
    for order_id, response in results:
        persisted = checked(client.get(f"/api/orders/{order_id}/campaign-redemption", headers=customer))
        if response.status_code == 200:
            assert persisted["campaign_id"] == campaign["id"] and persisted["status"] == "reserved"
        else:
            assert persisted is None
            assert checked(client.get(f"/api/orders/{order_id}", headers=customer))["status"] == "awaiting_price_approval"


def test_campaign_management_separates_vendor_and_admin_rights(discovery, admin, pg_client):
    data, client = discovery, pg_client
    _, administrator = admin
    owner = headers(data["owner"], "vendor_owner")
    foreign = headers(data["second_owner"], "vendor_owner")
    base = f"/api/vendors/{data['vendor']}/campaigns"
    foreign_base = f"/api/vendors/{data['second_vendor']}/campaigns"
    admin_base = "/api/admin/campaigns"
    assert client.get(base).status_code == 401
    assert client.get(base, headers=foreign).status_code == 403
    assert client.post(admin_base, headers=owner, json=campaign_body()).status_code == 403
    assert client.post(base, headers=owner, json=campaign_body(discount_value="100.01")).status_code == 422
    assert client.post(base, headers=owner, json=campaign_body(discount_type="fixed_amount",
                                                              maximum_discount_amount="10")).status_code == 422
    coded = campaign_body(campaign_code="  yAZ-10  ")
    draft = checked(client.post(base, headers=owner, json=coded), 201)
    assert draft["campaign_code"] == "YAZ-10" and draft["status"] == "draft"
    assert draft["vendor_id"] == data["vendor"] and draft["created_by"] == data["owner"]
    url = f"{base}/{draft['id']}"
    assert client.post(foreign_base, headers=foreign, json=campaign_body(campaign_code="yaz-10")).status_code == 409
    assert client.put(f"{foreign_base}/{draft['id']}", headers=foreign, json=coded).status_code == 404
    assert checked(client.put(url, headers=owner, json=coded | {"name": "Düzenlenen kampanya"}))["name"] == "Düzenlenen kampanya"
    assert client.patch(url + "/status", headers=owner, json={"status": "paused"}).status_code == 409
    assert checked(client.patch(url + "/status", headers=owner, json={"status": "active"}))["status"] == "active"
    assert client.put(url, headers=owner, json=coded).status_code == 409
    assert checked(client.get(base + "/active")) == []

    highlighted = campaign_body(campaign_type="featured_vendor", discount_type=None, discount_value=None)
    vendor_path = f"/api/vendors/{data['vendor']}"
    assert checked(client.get(vendor_path))["is_featured"] is False
    assert client.post(base, headers=owner, json=highlighted).status_code == 403
    assert client.post(admin_base, headers=administrator, json=highlighted).status_code == 403
    feature = create_active(client, admin_base, administrator, highlighted | {"vendor_id": data["vendor"]})
    assert checked(client.get(vendor_path))["is_featured"] is True
    assert checked(client.get(f"/api/vendors/{data['second_vendor']}"))["is_featured"] is False
    for endpoint in ("search", "recommendations"):
        results = checked(client.get(f"/api/vendors/{endpoint}", params={"district_id": data["districts"][0]}))
        assert {item["id"]: item["is_featured"] for item in results["items"]} == {
            data["vendor"]: True, data["second_vendor"]: False,
        }
    sitewide = create_active(client, admin_base, administrator, campaign_body())
    public = checked(client.get(base + "/active"))
    assert {item["id"] for item in public} == {feature["id"], sitewide["id"]}
    assert all("campaign_code" not in item and "created_by" not in item for item in public)
    assert checked(client.get(foreign_base + "/active"))[0]["id"] == sitewide["id"]
    assert client.patch(f"{base}/{feature['id']}/status", headers=owner, json={"status": "paused"}).status_code == 404
    checked(client.patch(f"{admin_base}/{feature['id']}/status", headers=administrator, json={"status": "paused"}))
    assert checked(client.get(vendor_path))["is_featured"] is False
    for status in ("paused", "active", "ended"):
        assert checked(client.patch(url + "/status", headers=owner, json={"status": status}))["status"] == status
    assert client.patch(url + "/status", headers=owner, json={"status": "active"}).status_code == 409


def test_admin_campaign_list_filters_turkish_text_and_literal_wildcards(admin, pg_client):
    _, administrator = admin
    base = "/api/admin/campaigns"
    draft = checked(pg_client.post(base, headers=administrator, json=campaign_body(
        name="KIŞ indirimi", description="Müşteriye %10 indirim", campaign_code="SUNUM-10",
    )), 201)
    active = create_active(pg_client, base, administrator, campaign_body(
        name="Kış bakımı", description="Müşteriye 110 puan", campaign_code="SUNUM-20",
    ))

    def ids(**filters):
        response = pg_client.get(base, headers=administrator, params=filters)
        return {item["id"] for item in checked(response)}

    assert ids(q="kış") == {draft["id"], active["id"]}
    assert ids(q="KIŞ", status="draft") == {draft["id"]}
    assert ids(q="kış", status="active") == {active["id"]}
    assert ids(q="%10") == {draft["id"]}
    assert ids(q="sunum-20") == {active["id"]}
    assert ids(q="_") == set()
    assert pg_client.get(base, headers=administrator, params={"status": "invalid"}).status_code == 422


def test_discount_preview_uses_saved_final_quote_and_counts_existing_reservations(facility, pg_client, pg_sessions):
    data, client = facility, pg_client
    owner = headers(data["owner"], "vendor_owner")
    customer = headers(data["customer"], "customer")
    base = f"/api/vendors/{data['vendor']}/campaigns"
    code = create_active(client, base, owner, campaign_body(
        campaign_code="CAPPED-10", maximum_discount_amount="30.00", maximum_redemptions=1,
    ))
    order = f"/api/orders/{data['order']}"
    path = order + "/campaign-preview"
    payload = {"campaign_code": " capped-10 "}
    assert client.post(path, headers=customer, json=payload).status_code == 409
    decide_quote(client, data)
    assert client.post(path, headers=headers(data["owner"], "customer"), json=payload).status_code == 404
    assert client.post(path, headers=customer, json={"campaign_id": code["id"]}).status_code == 404
    assert client.post(path, headers=customer, json=payload | {"base_amount": "5000"}).status_code == 422

    result = checked(client.post(path, headers=customer, json=payload))
    assert result["quote_type"] == "final" and result["mode"] == "preview"
    assert Decimal(result["base_amount"]) == Decimal("447.30")
    assert Decimal(result["discount_amount"]) == Decimal("30.00")
    assert Decimal(result["projected_total_amount"]) == Decimal("417.30")
    assert checked(client.get(order + "/campaign-redemption", headers=customer)) is None
    assert begin(pg_sessions, data).amount == Decimal("447.30")

    high_minimum = create_active(client, base, owner, campaign_body(minimum_order_amount="500"))
    assert client.post(path, headers=customer, json={"campaign_id": high_minimum["id"]}).status_code == 409
    with pg_sessions() as session:
        assert session.scalar(select(func.count()).select_from(CampaignRedemption)
                              .where(CampaignRedemption.campaign_id == code["id"])) == 0
        table = Table("campaign_redemptions", MetaData(), autoload_with=session.connection())
        values = {
            "campaign_id": code["id"], "order_id": data["orders"][1], "customer_id": data["customer"],
            "discount_amount": Decimal(result["discount_amount"]),
        }
        if "eligible_amount" in table.c:
            values["eligible_amount"] = Decimal(result["base_amount"])
        earlier_id = session.scalar(table.insert().values(**values).returning(table.c.id))
        session.commit()
    assert client.post(path, headers=customer, json=payload).status_code == 409

    with pg_sessions() as session:
        session.get(CampaignRedemption, earlier_id).status = "released"
        session.commit()
    assert checked(client.post(path, headers=customer, json=payload)) == result
    previous = checked(client.get(f"/api/orders/{data['orders'][1]}/campaign-redemption", headers=customer))
    assert previous["status"] == "released" and previous["released_at"]
    assert Decimal(previous["discount_amount"]) == Decimal(result["discount_amount"])


def test_order_estimate_preview_clamps_fixed_discount_to_stored_total(checkout, pg_client):
    data, client = checkout, pg_client
    owner = headers(data["owner"], "vendor_owner")
    customer = headers(data["customer"], "customer")
    saved = checked(submit(client, data), 201)
    base = f"/api/vendors/{data['vendor']}/campaigns"
    fixed = create_active(client, base, owner, campaign_body(discount_type="fixed_amount", discount_value="1000"))
    path = f"/api/orders/{saved['order']['id']}/campaign-preview"
    result = checked(client.post(path, headers=customer, json={"campaign_id": fixed["id"]}))
    assert result["quote_id"] == saved["estimate"]["id"] and result["quote_type"] == "estimate"
    assert Decimal(result["base_amount"]) == Decimal("330.00")
    assert Decimal(result["discount_amount"]) == Decimal("330.00")
    assert Decimal(result["projected_total_amount"]) == 0
