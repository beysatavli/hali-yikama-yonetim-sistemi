from datetime import datetime, timedelta, timezone
from decimal import Decimal

from sqlalchemy import MetaData, Table, func, select

from app.models.campaign import CampaignRedemption
from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked, facility  # noqa: F401
from test_order_estimates_postgresql import checkout, submit  # noqa: F401
from test_payments_postgresql import begin, decide_quote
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
    assert client.post(base, headers=owner, json=highlighted).status_code == 403
    assert client.post(admin_base, headers=administrator, json=highlighted).status_code == 403
    feature = create_active(client, admin_base, administrator, highlighted | {"vendor_id": data["vendor"]})
    sitewide = create_active(client, admin_base, administrator, campaign_body())
    public = checked(client.get(base + "/active"))
    assert {item["id"] for item in public} == {feature["id"], sitewide["id"]}
    assert all("campaign_code" not in item and "created_by" not in item for item in public)
    assert checked(client.get(foreign_base + "/active"))[0]["id"] == sitewide["id"]
    assert client.patch(f"{base}/{feature['id']}/status", headers=owner, json={"status": "paused"}).status_code == 404
    for status in ("paused", "active", "ended"):
        assert checked(client.patch(url + "/status", headers=owner, json={"status": status}))["status"] == status
    assert client.patch(url + "/status", headers=owner, json={"status": "active"}).status_code == 409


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
        assert session.scalar(select(func.count()).select_from(CampaignRedemption)) == 0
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
