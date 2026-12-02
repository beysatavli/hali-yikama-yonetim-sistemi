"""Ön fiyat ve atomik sipariş: mevcut Gamze SQL 01–44 üzerinde."""
from copy import deepcopy
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import event, func, inspect, select
from sqlalchemy.exc import IntegrityError

from app.models.appointment import Appointment
from app.models.carpet import Carpet
from app.models.carpet_stain import CarpetStain
from app.models.carpet_type import CarpetType
from app.models.extra_service import ExtraService
from app.models.location import District
from app.models.order import Order
from app.models.order_item_extra_service import OrderItemExtraService
from app.models.quote import Quote
from app.models.quote_item import QuoteItem
from app.models.stain_type import StainType
from app.models.user import User
from app.models.vendor import Vendor
from app.models.vendor_extra_service_price import VendorExtraServicePrice
from app.models.vendor_service import VendorServiceModel
from app.models.vendor_service_area import VendorServiceArea
from app.models.vendor_stain_price import VendorStainPrice
from test_appointments_postgresql import pg_client  # noqa: F401
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers
from test_vendor_discovery_postgresql import discovery  # noqa: F401


@pytest.fixture()
def checkout(discovery, pg_sessions):
    data = dict(discovery)
    with pg_sessions() as session:
        customer_id = session.get(Order, session.get(Appointment, data["appointments"][0]).order_id).customer_id
        carpet = Carpet(customer_id=customer_id, name="Salon", carpet_type_id=data["type"],
                        length_m=Decimal("2"), width_m=Decimal("3"))
        session.add(carpet)
        extras = []
        for unit, amount in [("per_sqm", "2"), ("per_carpet", "7"), ("fixed", "11"), ("per_stain", "5")]:
            service = ExtraService(code="test_" + uuid4().hex, name="Servis " + uuid4().hex)
            session.add(service)
            session.flush()
            price = VendorExtraServicePrice(vendor_id=data["vendor"], extra_service_id=service.id,
                                            pricing_unit=unit, unit_price=Decimal(amount))
            session.add(price)
            extras.append(service.id)
        session.commit()
        district = session.get(District, data["districts"][0])
        coffee = session.scalar(select(StainType.id).where(StainType.code == "coffee"))
        data.update(customer=customer_id, carpet=carpet.id, extras=extras, coffee=coffee)
        address = {"recipient_name": "Test Müşteri", "recipient_phone": "5550000000", "city_name": "İstanbul",
                   "district_name": district.name, "neighborhood": "Moda", "address_line": "Test Sokak No 1"}
        data["body"] = {"vendor_id": data["vendor"], "pickup_district_id": district.id, "delivery_district_id": district.id,
                        "pickup_address": address, "delivery_address": deepcopy(address), "items": [{"carpet_id": carpet.id}]}
    return data


def preview(client, data, body=None):
    response = client.post("/api/orders/preview", headers=headers(data["customer"], "customer"), json=body or data["body"])
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "private, no-store"
    return response.json()


def submit(client, data, body=None, token=None):
    body = deepcopy(body or data["body"])
    token = token or preview(client, data, body)["preview_token"]
    return client.post("/api/orders/with-estimate", headers=headers(data["customer"], "customer"), json={**body, "preview_token": token})


def counts(sessions):
    with sessions() as session:
        return [session.scalar(select(func.count()).select_from(model)) for model in
                (Order, Quote, QuoteItem, CarpetStain, OrderItemExtraService)]


def test_preview_calculates_tariffs_fees_without_writing(checkout, pg_sessions, pg_client):
    data = checkout
    before = counts(pg_sessions)
    result = preview(pg_client, data)
    assert result["total_amount"] == "330.00"
    assert result["minimum_order_amount"] == "100.00" and result["minimum_adjustment_applied"] is False
    assert result["conditional_return_fee"] == "30.00" and result["return_fee_included"] is False
    assert [(line["line_type"], line["line_total"]) for line in result["items"]] == [
        ("washing", "300.00"), ("pickup_fee", "10.00"), ("delivery_fee", "20.00"),
    ]
    assert result["items"][0]["quantity"] == "6.000000"
    assert preview(pg_client, data) == result
    assert counts(pg_sessions) == before


def test_vendor_area_fee_update_changes_customer_preview(checkout, pg_client):
    data = checkout
    original = preview(pg_client, data)
    owner = headers(data["owner"], "vendor_owner")
    area_id = data["areas"][0]

    updated = pg_client.patch(
        f"/api/vendor-service-areas/{area_id}", headers=owner, json={"pickup_fee": "45.75"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["pickup_fee"] == 45.75
    listed = pg_client.get(f"/api/vendor-service-areas/vendor/{data['vendor']}", headers=owner)
    assert listed.status_code == 200, listed.text
    saved = next(area for area in listed.json() if area["id"] == area_id)
    assert (saved["pickup_fee"], saved["delivery_fee"], saved["return_fee"]) == (45.75, 20, 30)

    assert submit(pg_client, data, token=original["preview_token"]).status_code == 409
    refreshed = preview(pg_client, data)
    assert refreshed["total_amount"] == "365.75"
    assert refreshed["conditional_return_fee"] == "30.00"
    pickup = next(item for item in refreshed["items"] if item["line_type"] == "pickup_fee")
    assert pickup["line_total"] == "45.75"


def test_checkout_records_exactly_the_preview_terms_acknowledged_by_the_customer(checkout, pg_client):
    data = checkout
    customer = headers(data["customer"], "customer")
    pricing = preview(pg_client, data)
    terms = pricing["service_terms"]
    assert "garanti edilemez" in terms["text"] and "30.00 TRY" in terms["text"]

    payload = {**data["body"], "preview_token": pricing["preview_token"]}
    path = "/api/orders/with-estimate"
    assert pg_client.post(path, headers=customer, json=payload | {"terms_version": "old"}).status_code == 409
    result = pg_client.post(path, headers=customer, json=payload | {"terms_version": terms["version"]})
    assert result.status_code == 201, result.text
    policy_path = f"/api/orders/{result.json()['order']['id']}/policies"
    owner = headers(data["owner"], "vendor_owner")
    area_id = data["areas"][0]
    assert pg_client.patch(f"/api/vendor-service-areas/{area_id}", headers=owner, json={"return_fee": "50.00"}).status_code == 200
    recorded = pg_client.get(policy_path, headers=customer).json()["terms"]
    assert recorded["accepted"] and recorded["accepted_at"]
    assert {key: recorded[key] for key in ("version", "text")} == terms


@pytest.mark.parametrize(
    ("kind", "catalog_key", "unit"),
    [("carpets", "wool", "per_sqm"), ("stains", "coffee", "per_stain"), ("extras", "odor_removal", "fixed")],
)
def test_vendor_tariff_management_uses_stored_catalog_and_active_membership(checkout, pg_client, pg_sessions, kind, catalog_key, unit):
    data = checkout
    owner = headers(data["owner"], "vendor_owner")
    foreign = headers(data["second_owner"], "vendor_owner")
    path = f"/api/vendor-pricing/{data['vendor']}/{kind}"
    catalog_model = {"carpets": CarpetType, "stains": StainType, "extras": ExtraService}[kind]
    with pg_sessions() as session:
        catalog_id = session.scalar(select(catalog_model.id).where(catalog_model.code == catalog_key))
    body = {"catalog_id": catalog_id, "unit_price": "12.34", "pricing_unit": unit}

    assert pg_client.get(path, headers=foreign).status_code == 403
    assert pg_client.post(path, headers=owner, json={**body, "unit_price": "1.001"}).status_code == 422
    response = pg_client.post(path, headers=owner, json=body)
    assert response.status_code == 201, response.text
    created = response.json()
    assert created["unit_price"] == 12.34 and created["pricing_unit"] == unit
    assert pg_client.post(path, headers=owner, json=body).status_code == 409
    price_path = f"{path}/{created['id']}"
    assert pg_client.patch(price_path, headers=foreign, json={"unit_price": "0"}).status_code == 403
    foreign_path = f"/api/vendor-pricing/{data['second_vendor']}/{kind}/{created['id']}"
    assert pg_client.delete(foreign_path, headers=foreign).status_code == 404

    updated = pg_client.patch(price_path, headers=owner, json={"unit_price": "13.50", "is_active": False})
    assert updated.status_code == 200, updated.text
    stored = pg_client.get(path, headers=owner).json()
    assert catalog_id in {item["id"] for item in stored["catalog"]}
    assert updated.json() in stored["prices"]
    assert updated.json()["unit_price"] == 13.50 and not updated.json()["is_active"]
    assert pg_client.patch(price_path, headers=owner, json={"is_active": True}).json()["is_active"]
    assert pg_client.delete(price_path, headers=owner).status_code == 204
    assert created["id"] not in {row["id"] for row in pg_client.get(path, headers=owner).json()["prices"]}


def test_panel_tariffs_update_customer_estimate_without_automatic_stain_charge(checkout, pg_client):
    data = checkout
    body = deepcopy(data["body"])
    body["items"][0].update(extra_services=[{"extra_service_id": data["extras"][2]}],
                            stains=[{"stain_type_id": data["coffee"], "quantity": 2}])
    original = preview(pg_client, data, body)
    owner = headers(data["owner"], "vendor_owner")
    path = f"/api/vendor-pricing/{data['vendor']}"
    changes = [("carpets", data["type"], "60.00"), ("extras", data["extras"][2], "19.25")]
    for kind, catalog_id, amount in changes:
        rows = pg_client.get(f"{path}/{kind}", headers=owner).json()["prices"]
        price_id = next(row["id"] for row in rows if row["catalog_id"] == catalog_id)
        response = pg_client.patch(f"{path}/{kind}/{price_id}", headers=owner, json={"unit_price": amount})
        assert response.status_code == 200, response.text
    stain = pg_client.post(f"{path}/stains", headers=owner, json={
        "catalog_id": data["coffee"], "unit_price": "35.00", "pricing_unit": "per_stain",
    })
    assert stain.status_code == 201, stain.text

    assert submit(pg_client, data, body, original["preview_token"]).status_code == 409
    renewed = preview(pg_client, data, body)
    amounts = {row["line_type"]: row["line_total"] for row in renewed["items"]}
    assert amounts == {"washing": "360.00", "extra_service": "19.25", "pickup_fee": "10.00", "delivery_fee": "20.00"}
    assert renewed["total_amount"] == "409.25"


def test_minimum_difference_is_never_automatically_added(checkout, pg_sessions, pg_client):
    data = checkout
    with pg_sessions() as session:
        session.get(Vendor, data["vendor"]).minimum_order_amount = Decimal("1000")
        session.commit()
    result = preview(pg_client, data)
    assert result["total_amount"] == "330.00"
    assert result["minimum_adjustment_applied"] is False
    assert "below_vendor_minimum" in {warning["code"] for warning in result["warnings"]}
    created = submit(pg_client, data)
    assert created.status_code == 201, created.text
    assert created.json()["estimate"]["total_amount"] == 330
    assert "minimum_adjustment" not in {line["line_type"] for line in created.json()["estimate"]["items"]}


def test_all_extra_service_units_and_reports_are_saved_atomically(checkout, pg_sessions, pg_client):
    data = checkout
    body = deepcopy(data["body"])
    body["items"][0].update(extra_services=[{"extra_service_id": id, "customer_note": "Müşteri talebi"} for id in data["extras"]],
                            stains=[{"stain_type_id": data["coffee"], "quantity": 3, "severity": "medium"}])
    calculated = preview(pg_client, data, body)
    assert calculated["total_amount"] == "375.00"
    response = submit(pg_client, data, body, calculated["preview_token"])
    assert response.status_code == 201, response.text
    result = response.json()
    order, quote = result["order"], result["estimate"]
    assert order["status"] == "pending" and quote["quote_type"] == "estimate" and quote["status"] == "sent"
    assert quote["decision"] is None and quote["total_amount"] == 375
    assert len(order["items"][0]["requested_extra_services"]) == 4
    assert order["items"][0]["declared_has_stains"] is True
    assert {row["pricing_unit"]: row["line_total"] for row in quote["items"] if row["line_type"] == "extra_service"} == {
        "per_sqm": 12, "per_carpet": 7, "fixed": 11, "per_stain": 15,
    }
    assert all(row["inspection_id"] is None for row in quote["items"])
    with pg_sessions() as session:
        stain = session.scalar(select(CarpetStain).where(CarpetStain.order_item_id == order["items"][0]["id"]))
        assert stain.source == "customer" and stain.reported_by == data["customer"] and stain.quantity == 3
        session.get(Carpet, data["carpet"]).length_m = Decimal("10")
        tariff = session.scalar(select(VendorServiceModel).where(VendorServiceModel.vendor_id == data["vendor"]))
        tariff.price_per_sqm = Decimal("99")
        session.commit()
    customer = headers(data["customer"], "customer")
    saved = pg_client.get(f"/api/quotes/order/{order['id']}", headers=customer).json()[0]
    assert saved["total_amount"] == 375 and saved["items"][0]["length_m"] == 2
    reread = pg_client.get(f"/api/orders/{order['id']}", headers=customer).json()
    assert reread["items"][0]["requested_extra_services"] == order["items"][0]["requested_extra_services"]
    assert pg_client.post(f"/api/quotes/{quote['id']}/decision", headers=customer, json={"decision": "accepted"}).status_code == 409
    assert pg_client.patch(f"/api/orders/{order['id']}/status?new_status=washing", headers=headers(data["owner"], "vendor_owner")).status_code == 422


@pytest.mark.parametrize("change", ["price", "fee", "return_fee", "minimum", "carpet", "extra", "address"])
def test_changed_preview_is_rejected_without_creating_order(checkout, pg_sessions, pg_client, change):
    data = checkout
    body = deepcopy(data["body"])
    body["items"][0]["extra_services"] = [{"extra_service_id": data["extras"][1]}]
    result = preview(pg_client, data, body)
    with pg_sessions() as session:
        if change == "price":
            session.scalar(select(VendorServiceModel).where(VendorServiceModel.vendor_id == data["vendor"])).price_per_sqm = Decimal("51")
        elif change == "fee":
            session.get(VendorServiceArea, data["areas"][0]).pickup_fee = Decimal("11")
        elif change == "return_fee":
            session.get(VendorServiceArea, data["areas"][0]).return_fee = Decimal("31")
        elif change == "minimum":
            session.get(Vendor, data["vendor"]).minimum_order_amount = Decimal("101")
        elif change == "carpet":
            session.get(Carpet, data["carpet"]).width_m = Decimal("4")
        elif change == "extra":
            session.scalar(select(VendorExtraServicePrice).where(VendorExtraServicePrice.extra_service_id == data["extras"][1])).unit_price = Decimal("8")
        else:
            body["pickup_address"]["address_line"] = "Değişen Sokak No 2"
        session.commit()
    before = counts(pg_sessions)
    response = submit(pg_client, data, body, result["preview_token"])
    assert response.status_code == 409, response.text
    assert counts(pg_sessions) == before


def test_same_total_with_changed_fee_distribution_still_requires_new_preview(checkout, pg_sessions, pg_client):
    data = checkout
    token = preview(pg_client, data)["preview_token"]
    with pg_sessions() as session:
        area = session.get(VendorServiceArea, data["areas"][0])
        area.pickup_fee, area.delivery_fee = Decimal("15"), Decimal("15")
        session.commit()
    assert preview(pg_client, data)["total_amount"] == "330.00"
    assert submit(pg_client, data, token=token).status_code == 409


def test_quote_write_failure_rolls_back_order_extras_and_reports(checkout, pg_sessions, pg_client):
    data = checkout
    body = deepcopy(data["body"])
    body["items"][0].update(extra_services=[{"extra_service_id": data["extras"][1]}],
                            stains=[{"stain_type_id": data["coffee"]}])
    token = preview(pg_client, data, body)["preview_token"]
    before = counts(pg_sessions)

    def reject_line(*args):
        raise IntegrityError("Test: teklif kalemi kaydedilemedi", {}, Exception("injected failure"))

    event.listen(QuoteItem, "before_insert", reject_line)
    try:
        response = submit(pg_client, data, body, token)
    finally:
        event.remove(QuoteItem, "before_insert", reject_line)
    assert response.status_code == 409, response.text
    assert counts(pg_sessions) == before


def test_decimal_rounding_matches_postgresql_generated_line_total(checkout, pg_client):
    data = checkout
    body = deepcopy(data["body"])
    body["items"][0].update(declared_length_m="0.001", declared_width_m="0.100")
    calculated = preview(pg_client, data, body)
    assert calculated["items"][0]["line_total"] == "0.01" and calculated["total_amount"] == "30.01"
    created = submit(pg_client, data, body, calculated["preview_token"])
    assert created.status_code == 201, created.text
    assert created.json()["estimate"]["total_amount"] == 30.01


@pytest.mark.parametrize("change,expected", [
    ("foreign_carpet", 422), ("archived_carpet", 422), ("missing_measurement", 422), ("huge_measurement", 422),
    ("inactive_customer", 403), ("revoked_customer_role", 403), ("inactive_owner", 404), ("unapproved_vendor", 404),
    ("inactive_type", 409), ("inactive_price", 409), ("nan_price", 409), ("inactive_area", 409),
    ("wrong_city", 422), ("wrong_district", 422), ("inactive_extra", 409), ("stain_without_name", 422),
    ("per_stain_without_report", 422),
])
def test_invalid_checkout_context_is_rejected(checkout, pg_sessions, pg_client, change, expected):
    data = checkout
    body = deepcopy(data["body"])
    with pg_sessions() as session:
        carpet = session.get(Carpet, data["carpet"])
        if change == "foreign_carpet":
            carpet.customer_id = data["second_owner"]
        elif change == "archived_carpet":
            carpet.is_active = False
        elif change == "missing_measurement":
            carpet.length_m = carpet.width_m = None
        elif change == "huge_measurement":
            carpet.length_m = carpet.width_m = Decimal("99999")
        elif change == "inactive_customer":
            session.get(User, data["customer"]).is_active = False
        elif change == "revoked_customer_role":
            customer = session.get(User, data["customer"])
            customer.roles.clear()
        elif change == "inactive_owner":
            session.get(User, data["owner"]).is_active = False
        elif change == "unapproved_vendor":
            session.get(Vendor, data["vendor"]).status = "suspended"
        elif change == "inactive_type":
            session.get(CarpetType, data["type"]).is_active = False
        elif change in {"inactive_price", "nan_price"}:
            price = session.scalar(select(VendorServiceModel).where(VendorServiceModel.vendor_id == data["vendor"]))
            if change == "inactive_price":
                price.is_active = False
            else:
                price.price_per_sqm = Decimal("NaN")
        elif change == "inactive_area":
            session.get(VendorServiceArea, data["areas"][0]).is_active = False
        elif change == "wrong_city":
            body["delivery_address"]["city_name"] = "Ankara"
        elif change == "wrong_district":
            body["delivery_district_id"] = data["districts"][1]
        elif change == "inactive_extra":
            session.get(ExtraService, data["extras"][0]).is_active = False
            body["items"][0]["extra_services"] = [{"extra_service_id": data["extras"][0]}]
        elif change == "stain_without_name":
            other = session.scalar(select(StainType.id).where(StainType.code == "other"))
            body["items"][0]["stains"] = [{"stain_type_id": other}]
        else:
            body["items"][0]["extra_services"] = [{"extra_service_id": data["extras"][3]}]
        session.commit()
    before = counts(pg_sessions)
    response = pg_client.post("/api/orders/preview", headers=headers(data["customer"], "customer"), json=body)
    assert response.status_code == expected, response.text
    assert counts(pg_sessions) == before


def test_input_contract_and_tampered_preview_token(checkout, pg_client):
    data, client = checkout, pg_client
    assert client.post("/api/orders/preview", json=data["body"]).status_code == 401
    assert client.post("/api/orders/preview", headers=headers(data["owner"], "vendor_owner"), json=data["body"]).status_code == 403
    token = preview(client, data)["preview_token"]
    for mutation in ("duplicate_carpet", "duplicate_extra", "forged_amount", "missing_token", "false_stains"):
        body = deepcopy(data["body"])
        body["preview_token"] = token
        if mutation == "duplicate_carpet":
            body["items"] *= 2
        elif mutation == "duplicate_extra":
            body["items"][0]["extra_services"] = [{"extra_service_id": data["extras"][0]}] * 2
        elif mutation == "forged_amount":
            body["total_amount"] = 1
        elif mutation == "missing_token":
            body.pop("preview_token")
        else:
            body["items"][0].update(declared_has_stains=False, stains=[{"stain_type_id": data["coffee"]}])
        assert client.post("/api/orders/with-estimate", headers=headers(data["customer"], "customer"), json=body).status_code == 422
    assert submit(client, data, token="0" * 64).status_code == 409


def test_different_district_fees_and_canonical_address_snapshot(checkout, pg_sessions, pg_client):
    data = checkout
    body = deepcopy(data["body"])
    with pg_sessions() as session:
        area = session.get(VendorServiceArea, data["areas"][1])
        area.delivery_fee, area.return_fee = Decimal("35"), Decimal("45")
        name = session.get(District, data["districts"][1]).name
        session.commit()
    body["delivery_district_id"] = data["districts"][1]
    body["delivery_address"].update(city_name=" İSTANBUL ", district_name=name.upper())
    calculated = preview(pg_client, data, body)
    assert calculated["total_amount"] == "345.00" and calculated["conditional_return_fee"] == "45.00"
    created = submit(pg_client, data, body, calculated["preview_token"])
    assert created.status_code == 201, created.text
    delivery = next(address for address in created.json()["order"]["addresses"] if address["address_type"] == "delivery")
    assert delivery["city_name"] == "İstanbul"
    assert delivery["district_name"] == name


def test_requested_extra_model_matches_gamze_sql(pg_sessions):
    engine = pg_sessions.kw["bind"]
    columns = {column["name"]: column for column in inspect(engine).get_columns("order_item_extra_services")}
    assert set(columns) == set(OrderItemExtraService.__table__.columns.keys())
    for column in OrderItemExtraService.__table__.columns:
        actual = columns[column.name]
        assert column.type.compile(dialect=engine.dialect) == actual["type"].compile(dialect=engine.dialect)
        assert column.nullable == actual["nullable"]


def test_multiple_carpets_keep_their_quantities_and_shared_fees_once(checkout, pg_sessions, pg_client):
    data = checkout
    body = deepcopy(data["body"])
    with pg_sessions() as session:
        carpet = Carpet(customer_id=data["customer"], name="Koridor", carpet_type_id=data["type"],
                        length_m=Decimal("1"), width_m=Decimal("2"))
        session.add(carpet)
        session.commit()
        second_id = carpet.id
    body["items"][0]["extra_services"] = [{"extra_service_id": data["extras"][1]}]
    body["items"].append({"carpet_id": second_id})
    result = preview(pg_client, data, body)
    assert result["total_amount"] == "437.00"
    created = submit(pg_client, data, body, result["preview_token"])
    assert created.status_code == 201, created.text
    rows = created.json()["estimate"]["items"]
    order_items = {item["id"]: item["carpet_id"] for item in created.json()["order"]["items"]}
    assert {order_items[row["order_item_id"]]: row["quantity"] for row in rows if row["line_type"] == "washing"} == {
        data["carpet"]: 6, second_id: 2,
    }
    assert len([row for row in rows if row["line_type"] in {"pickup_fee", "delivery_fee"}]) == 2


def test_reported_stains_do_not_add_an_unrequested_stain_charge(checkout, pg_client):
    data = checkout
    body = deepcopy(data["body"])
    body["items"][0]["stains"] = [{"stain_type_id": data["coffee"], "quantity": 2}]
    result = preview(pg_client, data, body)
    assert result["total_amount"] == "330.00"
    assert "stain_assessment_pending" in {warning["code"] for warning in result["warnings"]}
    assert "stain_treatment" not in {row["line_type"] for row in result["items"]}


@pytest.mark.parametrize("unit,quantity,line_total,total", [
    ("per_stain", "3.000000", "61.50", "391.50"),
    ("per_sqm", "6.000000", "123.00", "453.00"),
    ("per_carpet", "1.000000", "20.50", "350.50"),
    ("fixed", "1.000000", "20.50", "350.50"),
])
def test_selected_stain_treatment_groups_reports_and_persists_the_estimated_price(
    checkout, pg_client, unit, quantity, line_total, total,
):
    data = checkout
    owner = headers(data["owner"], "vendor_owner")
    tariff_url = f"/api/vendor-pricing/{data['vendor']}/stains"
    tariff = pg_client.post(tariff_url, headers=owner, json={
        "catalog_id": data["coffee"], "unit_price": "20.50", "pricing_unit": unit,
    })
    assert tariff.status_code == 201, tariff.text
    tariff_id = tariff.json()["id"]
    body = deepcopy(data["body"])
    body["items"][0].update(stain_treatment_requested=True, stains=[
        {"stain_type_id": data["coffee"], "quantity": 1, "position_description": "Orta"},
        {"stain_type_id": data["coffee"], "quantity": 2, "position_description": "Sağ kenar"},
    ])
    result = preview(pg_client, data, body)
    row, = [line for line in result["items"] if line["line_type"] == "stain_treatment"]
    assert (row["pricing_unit"], row["quantity"], row["line_total"], row["item_index"]) == (unit, quantity, line_total, 0)
    assert result["total_amount"] == total
    assert {"stain_assessment_pending", "stain_tariff_unavailable"}.isdisjoint(
        warning["code"] for warning in result["warnings"]
    )

    changed = pg_client.patch(f"{tariff_url}/{tariff_id}", headers=owner, json={"unit_price": "21.50"})
    assert changed.status_code == 200, changed.text
    assert submit(pg_client, data, body, result["preview_token"]).status_code == 409
    restored = pg_client.patch(f"{tariff_url}/{tariff_id}", headers=owner, json={"unit_price": "20.50"})
    assert restored.status_code == 200, restored.text
    response = submit(pg_client, data, body, result["preview_token"])
    assert response.status_code == 201, response.text
    saved = response.json()
    item, = saved["order"]["items"]
    assert item["stain_treatment_requested"] is True
    assert saved["pricing"] == result
    saved_row, = [line for line in saved["estimate"]["items"] if line["line_type"] == "stain_treatment"]
    assert saved_row["order_item_id"] == item["id"] and saved_row["inspection_id"] is None
    assert saved_row["line_total"] == float(line_total)
    assert saved["estimate"]["total_amount"] == float(total)


def test_selected_stain_treatment_warns_when_tariff_is_unavailable_and_blocks_duplicate_services(
    checkout, pg_sessions, pg_client,
):
    data = checkout
    with pg_sessions.begin() as session:
        extra_id = session.scalar(select(ExtraService.id).where(ExtraService.code == "professional_stain_removal"))
        oil_id = session.scalar(select(StainType.id).where(StainType.code == "oil"))
        session.add_all([
            VendorStainPrice(vendor_id=data["vendor"], stain_type_id=data["coffee"],
                             unit_price=Decimal("10"), pricing_unit="per_stain", is_active=False),
            VendorStainPrice(vendor_id=data["second_vendor"], stain_type_id=data["coffee"],
                             unit_price=Decimal("80"), pricing_unit="per_stain"),
            VendorStainPrice(vendor_id=data["vendor"], stain_type_id=oil_id,
                             unit_price=Decimal("12.30"), pricing_unit="per_stain"),
            VendorExtraServicePrice(vendor_id=data["vendor"], extra_service_id=extra_id,
                                    unit_price=Decimal("80"), pricing_unit="per_carpet"),
        ])
    customer = headers(data["customer"], "customer")
    body = deepcopy(data["body"])
    item = body["items"][0]
    item["stain_treatment_requested"] = True
    path = "/api/orders/preview"
    assert pg_client.post(path, headers=customer, json=body).status_code == 422
    item["stains"] = [{"stain_type_id": data["coffee"], "quantity": 2}, {"stain_type_id": oil_id, "quantity": 2}]
    result = preview(pg_client, data, body)
    assert result["total_amount"] == "354.60"
    missing, = [warning for warning in result["warnings"] if warning["code"] == "stain_tariff_unavailable"]
    assert missing["stain_type_id"] == data["coffee"] and missing["item_index"] == 0
    priced, = [line for line in result["items"] if line["line_type"] == "stain_treatment"]
    assert priced["description"] == "Yağ leke işlemi" and priced["line_total"] == "24.60"
    created = submit(pg_client, data, body, result["preview_token"])
    assert created.status_code == 201, created.text
    assert created.json()["order"]["items"][0]["stain_treatment_requested"] is True

    item["extra_services"] = [{"extra_service_id": extra_id}]
    assert pg_client.post(path, headers=customer, json=body).status_code == 422
    item["stain_treatment_requested"] = False
    assert preview(pg_client, data, body)["total_amount"] == "410.00"


def test_estimate_is_preserved_when_later_final_quote_is_accepted(checkout, pg_client):
    data, client = checkout, pg_client
    response = submit(client, data)
    assert response.status_code == 201, response.text
    created = response.json()
    order_id, item_id = created["order"]["id"], created["order"]["items"][0]["id"]
    owner, customer = headers(data["owner"], "vendor_owner"), headers(data["customer"], "customer")
    for status in ("pickup_scheduled", "picked_up", "at_facility", "under_inspection"):
        response = client.patch(f"/api/orders/{order_id}/status", headers=owner, params={"new_status": status})
        assert response.status_code == 200, response.text
    response = client.post(f"/api/inspections/order-item/{item_id}", headers=owner, json={
        "carpet_type_id": data["type"], "length_m": "2", "width_m": "3", "has_stains": False,
    })
    assert response.status_code == 201, response.text
    inspection_id = response.json()["id"]
    response = client.post("/api/quotes/", headers=owner, json={"order_id": order_id, "quote_type": "final"})
    assert response.status_code == 201 and response.json()["version_number"] == 2, response.text
    quote_id = response.json()["id"]
    response = client.post(f"/api/quotes/{quote_id}/items", headers=owner, json={
        "line_type": "washing", "description": "Kontrollü yıkama", "pricing_unit": "per_sqm", "quantity": "6",
        "unit_price": "60", "order_item_id": item_id, "inspection_id": inspection_id,
    })
    assert response.status_code == 201, response.text
    assert client.patch(f"/api/quotes/{quote_id}/send", headers=owner, json={}).status_code == 200
    response = client.post(f"/api/quotes/{quote_id}/decision", headers=customer, json={"decision": "accepted"})
    assert response.status_code == 200 and response.json()["decision"]["total_amount"] == 360, response.text
    history = client.get(f"/api/quotes/order/{order_id}", headers=customer).json()
    assert [(quote["quote_type"], quote["total_amount"]) for quote in history] == [("final", 360), ("estimate", 330)]
    assert history[1]["decision"] is None
    assert client.get(f"/api/orders/{order_id}", headers=customer).json()["status"] == "awaiting_payment"
