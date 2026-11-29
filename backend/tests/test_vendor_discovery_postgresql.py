"""Firma keşfi ve hizmet bölgeleri: Gamze SQL 04/06/10/34/35 sözleşmesi."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import func, inspect, select

from app.models.appointment import Appointment
from app.models.carpet_type import CarpetType
from app.models.location import City, District
from app.models.user import User
from app.models.vendor import Vendor
from app.models.vendor_service import VendorServiceModel
from app.models.vendor_service_area import VendorServiceArea
from app.models.vendor_staff import VendorStaff, VendorStaffRole
from app.models.vendor_time_slot import VendorTimeSlot
from app.services.vendor_discovery_service import ServiceAreaService
from test_appointments_postgresql import pg_client, race  # noqa: F401
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


@pytest.fixture()
def discovery(pg_sessions, pg_logistics):
    data = dict(pg_logistics)
    prefix = uuid4().hex
    with pg_sessions() as session:
        cities = []
        for plate, name in [("34", "İstanbul"), ("06", "Ankara")]:
            city = session.scalar(select(City).where(City.plate_code == plate))
            if city is None:
                city = City(plate_code=plate, name=name)
                session.add(city)
                session.flush()
            cities.append(city)
        districts = [District(city_id=city.id, name=prefix + str(i)) for i, city in enumerate([cities[0], cities[0], cities[1]])]
        carpet_type = CarpetType(code="test_" + prefix, name="Test halı " + prefix)
        session.add_all([*districts, carpet_type])
        session.flush()
        a = session.get(Vendor, data["vendor"])
        a.company_name, a.estimated_service_days, a.minimum_order_amount = prefix + " A", 3, Decimal("100")
        owner_b = User(full_name="İkinci sahip", phone_number=uuid4().hex[:20], password_hash="unused")
        session.add(owner_b)
        session.flush()
        b = Vendor(owner_user_id=owner_b.id, company_name=prefix + " B", phone_number="5550000001",
                   status="approved", reviewed_by=owner_b.id, reviewed_at=datetime.now(timezone.utc),
                   minimum_order_amount=Decimal("200"))
        session.add(b)
        session.flush()
        areas = [VendorServiceArea(vendor_id=vendor.id, district_id=district.id, pickup_fee=Decimal("10"),
                                  delivery_fee=Decimal("20"), return_fee=Decimal("30"))
                 for vendor, district in [(a, districts[0]), (a, districts[1]), (b, districts[0]), (b, districts[2])]]
        session.add_all(areas)
        session.add_all([VendorServiceModel(vendor_id=vendor.id, carpet_type_id=carpet_type.id, price_per_sqm=price)
                         for vendor, price in [(a, Decimal("50")), (b, Decimal("80"))]])
        session.commit()
        data.update(prefix=prefix, second_vendor=b.id, second_owner=owner_b.id, type=carpet_type.id,
                    cities=[city.id for city in cities], districts=[district.id for district in districts],
                    areas=[area.id for area in areas])
        data["slot"] = session.get(Appointment, data["appointments"][0]).time_slot_id
    return data


def search(client, data, **filters):
    response = client.get("/api/vendors/search", params={"q": data["prefix"], **filters})
    assert response.status_code == 200, response.text
    return response.json()


def ids(result):
    return [row["id"] for row in result["items"]]


def test_catalog_uses_stored_cities_and_scopes_districts(discovery, pg_client):
    data, client = discovery, pg_client
    cities = client.get("/api/locations/cities").json()
    assert set(data["cities"]) <= {city["id"] for city in cities}
    districts = client.get(f"/api/locations/cities/{data['cities'][0]}/districts").json()
    assert set(data["districts"][:2]) <= {district["id"] for district in districts}
    assert data["districts"][2] not in {district["id"] for district in districts}
    assert client.get("/api/locations/cities/999999999/districts").status_code == 404
    assert client.get("/api/locations/cities", params={"q": "%"}).json() == []
    first = client.get("/api/locations/cities?limit=1").json()
    second = client.get("/api/locations/cities?limit=1&offset=1").json()
    assert len(first) == len(second) == 1 and first != second
    assert client.get("/api/locations/cities?limit=201").status_code == 422


def test_panel_firm_selection_and_minimum_price_respect_current_vendor_roles(discovery, pg_sessions, pg_client):
    data, client = discovery, pg_client
    owner = headers(data["owner"], "vendor_owner")
    with pg_sessions() as session:
        customer_id = session.get(Appointment, data["appointments"][0]).requested_by
    customer = headers(customer_id, "customer")
    other = headers(data["second_owner"], "vendor_owner")
    selector = "/api/vendors/accessible"
    primary, secondary = data["vendor"], data["second_vendor"]
    assert client.get(selector).status_code == 401
    assert client.get(selector, headers=customer).status_code == 403
    assert [row["id"] for row in client.get(selector, headers=owner).json()] == [primary]

    secondary_minimum = f"/api/vendors/{secondary}/minimum-order"
    assert client.patch(secondary_minimum, headers=owner, json={"minimum_order_amount": 50}).status_code == 403
    with pg_sessions() as session:
        staff = VendorStaff(vendor_id=secondary, user_id=data["owner"])
        session.add(staff)
        session.flush()
        role = VendorStaffRole(staff_id=staff.id, role_code="vendor_manager", assigned_by=data["second_owner"])
        session.add(role)
        session.flush()
        role_id = role.id
        session.commit()
    assert {row["id"] for row in client.get(selector, headers=owner).json()} == {primary, secondary}

    for invalid in (-1, "NaN", "1.234", None):
        assert client.patch(secondary_minimum, headers=owner, json={"minimum_order_amount": invalid}).status_code == 422
    response = client.patch(secondary_minimum, headers=owner, json={"minimum_order_amount": "51.20"})
    assert response.status_code == 200, response.text
    assert response.json()["minimum_order_amount"] == 51.2
    assert client.get(selector, headers=other).json()[0]["minimum_order_amount"] == 51.2
    with pg_sessions() as session:
        session.get(VendorStaffRole, role_id).revoked_by = data["second_owner"]
        session.commit()
    assert [row["id"] for row in client.get(selector, headers=owner).json()] == [primary]
    assert client.patch(secondary_minimum, headers=owner, json={"minimum_order_amount": 50}).status_code == 403


def test_panel_area_catalog_and_deletion_scope_vendor_access(discovery, pg_client):
    data, client = discovery, pg_client
    owner = headers(data["owner"], "vendor_owner")
    other = headers(data["second_owner"], "vendor_owner")
    base = f"/api/vendor-service-areas/vendor/{data['vendor']}"
    districts = client.get(base + "/districts", headers=owner)
    assert districts.status_code == 200, districts.text
    assert set(data["districts"]) <= {row["id"] for row in districts.json()}
    assert client.get(base + "/districts", headers=other).status_code == 403

    area_id = data["areas"][0]
    route = f"/api/vendor-service-areas/{area_id}"
    assert client.delete(route, headers=other).status_code == 403
    assert client.delete(route, headers=owner).status_code == 204
    assert client.delete(route, headers=owner).status_code == 404
    assert area_id not in [row["id"] for row in client.get(base, headers=owner).json()]
    assert client.put(f"{base}/district/{data['districts'][0]}", headers=owner, json={}).status_code == 200


def test_area_upsert_patch_archive_and_public_visibility(discovery, pg_client):
    data, client = discovery, pg_client
    owner = headers(data["owner"], "vendor_owner")
    path = f"/api/vendor-service-areas/vendor/{data['vendor']}/district/{data['districts'][2]}"
    body = {"pickup_fee": "12.50", "delivery_fee": "25.25", "return_fee": "40.00", "is_active": True}
    first = client.put(path, headers=owner, json=body)
    assert first.status_code == 200, first.text
    area = first.json()
    assert area["city_id"] == data["cities"][1] and area["pickup_fee"] == 12.5
    assert client.put(path, headers=owner, json=body).json()["id"] == area["id"]
    archived = client.patch(f"/api/vendor-service-areas/{area['id']}", headers=owner, json={"is_active": False})
    assert archived.status_code == 200 and archived.json()["delivery_fee"] == 25.25
    public = client.get(f"/api/vendors/{data['vendor']}/service-areas").json()
    assert area["id"] not in {row["id"] for row in public}
    private = client.get(f"/api/vendor-service-areas/vendor/{data['vendor']}", headers=owner).json()
    assert area["id"] in {row["id"] for row in private}
    assert client.patch(f"/api/vendor-service-areas/{area['id']}", headers=owner, json={"is_active": True}).status_code == 200
    assert client.put(path.rsplit("/", 1)[0] + "/999999999", headers=owner, json={}).status_code == 404
    assert client.patch("/api/vendor-service-areas/999999999", headers=owner, json={"is_active": True}).status_code == 404


@pytest.mark.parametrize("body", [
    {}, {"pickup_fee": None}, {"pickup_fee": "NaN"}, {"pickup_fee": "Infinity"},
    {"pickup_fee": -1}, {"pickup_fee": "1.001"}, {"pickup_fee": "10000000000"},
    {"is_active": "false"}, {"vendor_id": 1}, {"district_id": 1},
])
def test_area_patch_rejects_invalid_or_protected_values(discovery, pg_client, body):
    data = discovery
    response = pg_client.patch(f"/api/vendor-service-areas/{data['areas'][0]}",
                               headers=headers(data["owner"], "vendor_owner"), json=body)
    assert response.status_code == 422, response.text


def test_area_permissions_use_current_database_membership(discovery, pg_sessions, pg_client):
    data, client = discovery, pg_client
    path = f"/api/vendor-service-areas/vendor/{data['vendor']}"
    area = f"/api/vendor-service-areas/{data['areas'][0]}"
    assert client.get(path).status_code == 401
    assert client.get(path, headers=headers(data["second_owner"], "vendor_owner")).status_code == 403
    assert client.patch(area, headers=headers(data["second_owner"], "vendor_owner"), json={"pickup_fee": 99}).status_code == 403
    staff_token = headers(data["courier"], "vendor_manager")
    assert client.patch(area, headers=staff_token, json={"pickup_fee": 99}).status_code == 403
    with pg_sessions() as session:
        role = VendorStaffRole(staff_id=data["staff"], role_code="operations_staff", assigned_by=data["owner"])
        session.add(role)
        session.commit()
        role_id = role.id
    assert client.get(path, headers=staff_token).status_code == 200
    assert client.patch(area, headers=staff_token, json={"pickup_fee": 99}).status_code == 403
    with pg_sessions() as session:
        role = session.get(VendorStaffRole, role_id)
        role.revoked_at, role.revoked_by = datetime.now(timezone.utc), data["owner"]
        manager = VendorStaffRole(staff_id=data["staff"], role_code="vendor_manager", assigned_by=data["owner"])
        session.add(manager)
        session.commit()
        role_id = manager.id
    assert client.patch(area, headers=staff_token, json={"pickup_fee": 99}).status_code == 200
    with pg_sessions() as session:
        role = session.get(VendorStaffRole, role_id)
        role.revoked_at, role.revoked_by = datetime.now(timezone.utc), data["owner"]
        session.commit()
    assert client.get(path, headers=staff_token).status_code == 403
    with pg_sessions() as session:
        session.get(User, data["owner"]).is_active = False
        session.commit()
    assert client.patch(area, headers=headers(data["owner"], "vendor_owner"), json={"pickup_fee": 99}).status_code == 403


def test_concurrent_area_upserts_create_one_row(discovery, pg_sessions):
    data = discovery
    payload = {"pickup_fee": Decimal("5"), "delivery_fee": Decimal("0"), "return_fee": Decimal("0"), "is_active": True}
    assert race(pg_sessions, [lambda session: ServiceAreaService.put_area(
        session, data["owner"], data["vendor"], data["districts"][2], payload,
    ) for _ in range(2)]) == ["ok", "ok"]
    with pg_sessions() as session:
        assert session.scalar(select(func.count()).select_from(VendorServiceArea).where(
            VendorServiceArea.vendor_id == data["vendor"], VendorServiceArea.district_id == data["districts"][2],
        )) == 1


def test_discovery_area_filters_do_not_duplicate_vendors(discovery, pg_client):
    data, client = discovery, pg_client
    result = search(client, data, city_id=data["cities"][0])
    assert ids(result) == [data["vendor"], data["second_vendor"]]
    assert len(result["items"][0]["service_areas"]) == 2
    assert ids(search(client, data, district_id=data["districts"][1])) == [data["vendor"]]
    assert ids(search(client, data, city_id=data["cities"][1])) == [data["second_vendor"]]
    assert ids(search(client, data, city_id=data["cities"][1], district_id=data["districts"][0])) == []
    assert ids(search(client, data, q="%")) == []
    assert ids(search(client, data, q="_")) == []
    assert ids(search(client, data, district_id=999999999)) == []


def test_discovery_prices_time_filters_and_stable_pagination(discovery, pg_client):
    data, client = discovery, pg_client
    result = search(client, data, carpet_type_id=data["type"], sort_by="price_per_sqm", sort_order="desc")
    assert ids(result) == [data["second_vendor"], data["vendor"]]
    assert [row["price_per_sqm"] for row in result["items"]] == [80, 50]
    assert ids(search(client, data, carpet_type_id=data["type"], max_price_per_sqm="50")) == [data["vendor"]]
    assert ids(search(client, data, max_minimum_order_amount="150")) == [data["vendor"]]
    assert ids(search(client, data, max_service_days=3)) == [data["vendor"]]
    assert ids(search(client, data, max_service_days=2)) == []
    assert ids(search(client, data, sort_by="estimated_service_days", sort_order="desc")) == [data["vendor"], data["second_vendor"]]
    first, second = search(client, data, limit=1), search(client, data, limit=1, offset=1)
    assert ids(first) == [data["vendor"]] and first["has_more"] is True
    assert ids(second) == [data["second_vendor"]] and second["has_more"] is False


@pytest.mark.parametrize("filters", [
    {"max_price_per_sqm": "50"}, {"sort_by": "price_per_sqm"}, {"max_price_per_sqm": "NaN"},
    {"pickup_from": "2026-12-01T00:00:00Z"},
    {"pickup_from": "2026-12-02T00:00:00Z", "pickup_until": "2026-12-01T00:00:00Z"},
    {"pickup_from": "2026-12-01T00:00:00", "pickup_until": "2026-12-02T00:00:00"},
    {"max_service_days": 0}, {"limit": 101}, {"sort_by": "rating"}, {"unexpected": "x"},
])
def test_discovery_filter_contract_rejects_invalid_requests(pg_client, filters):
    response = pg_client.get("/api/vendors/search", params=filters)
    assert response.status_code == 422, response.text


def test_inactive_prices_types_areas_and_nonfinite_values_are_hidden(discovery, pg_sessions, pg_client):
    data, client = discovery, pg_client
    with pg_sessions() as session:
        price = session.scalar(select(VendorServiceModel).where(VendorServiceModel.vendor_id == data["vendor"]))
        price.is_active = False
        session.commit()
    assert ids(search(client, data, carpet_type_id=data["type"])) == [data["second_vendor"]]
    with pg_sessions() as session:
        session.get(CarpetType, data["type"]).is_active = False
        session.get(VendorServiceArea, data["areas"][0]).pickup_fee = Decimal("NaN")
        session.get(VendorServiceArea, data["areas"][1]).is_active = False
        session.commit()
    assert ids(search(client, data, carpet_type_id=data["type"])) == []
    assert ids(search(client, data)) == [data["second_vendor"]]
    assert client.get(f"/api/vendors/{data['vendor']}/service-areas").json() == []
    assert client.get(f"/api/vendor-service-areas/vendor/{data['vendor']}", headers=headers(data["owner"], "vendor_owner")).status_code == 409
    fixed = client.put(f"/api/vendor-service-areas/vendor/{data['vendor']}/district/{data['districts'][0]}",
                       headers=headers(data["owner"], "vendor_owner"), json={"pickup_fee": 5})
    assert fixed.status_code == 200, fixed.text
    assert ids(search(client, data)) == [data["vendor"], data["second_vendor"]]
    with pg_sessions() as session:
        session.get(Vendor, data["vendor"]).minimum_order_amount = Decimal("NaN")
        session.commit()
    assert ids(search(client, data)) == [data["second_vendor"]]


@pytest.mark.parametrize("change", ["suspended", "deleted", "owner_inactive", "owner_deleted"])
def test_unavailable_vendor_is_hidden(discovery, pg_sessions, pg_client, change):
    data = discovery
    with pg_sessions() as session:
        vendor, owner = session.get(Vendor, data["vendor"]), session.get(User, data["owner"])
        if change == "suspended":
            vendor.status = "suspended"
        elif change == "deleted":
            vendor.status = "inactive"
            vendor.deleted_at = datetime.now(timezone.utc)
        elif change == "owner_inactive":
            owner.is_active = False
        else:
            owner.is_active = False
            owner.deleted_at = datetime.now(timezone.utc)
        session.commit()
    assert ids(search(pg_client, data)) == [data["second_vendor"]]
    assert pg_client.get(f"/api/vendors/{data['vendor']}/service-areas").status_code == 404


def test_available_pickup_uses_actual_capacity_and_full_time_window(discovery, pg_sessions, pg_client):
    data, client = discovery, pg_client
    result = search(client, data, available_pickup=True)
    assert ids(result) == [data["vendor"]]
    with pg_sessions() as session:
        slot = session.get(VendorTimeSlot, data["slot"])
        start, end = slot.starts_at, slot.ends_at
        slot.max_appointments = 2  # SQL fixture has two confirmed appointments.
        session.commit()
    assert ids(search(client, data, available_pickup=True)) == []
    with pg_sessions() as session:
        session.get(Appointment, data["appointments"][0]).status = "cancelled"
        session.commit()
    assert ids(search(client, data, pickup_from=start.isoformat(), pickup_until=end.isoformat())) == [data["vendor"]]
    assert ids(search(client, data, pickup_from=start.isoformat(), pickup_until=(end - timedelta(minutes=1)).isoformat())) == []
    with pg_sessions() as session:
        session.get(VendorTimeSlot, data["slot"]).is_active = False
        session.commit()
    assert ids(search(client, data, available_pickup=True)) == []


@pytest.mark.parametrize("model", [City, District, VendorServiceArea])
def test_models_match_gamze_sql_column_names_types_and_nullability(pg_sessions, model):
    engine = pg_sessions.kw["bind"]
    columns = {column["name"]: column for column in inspect(engine).get_columns(model.__tablename__)}
    assert set(columns) == set(model.__table__.columns.keys())
    for column in model.__table__.columns:
        actual = columns[column.name]
        assert column.type.compile(dialect=engine.dialect) == actual["type"].compile(dialect=engine.dialect)
        assert column.nullable == actual["nullable"]


def test_demo_seed_reuses_existing_catalog_and_preserves_area_settings(pg_sessions, monkeypatch, capsys):
    from app.scripts import seed_demo

    # Only a disposable SQL database is used; the real demo guard remains intact.
    monkeypatch.setattr(seed_demo, "require_demo_database", lambda: None)
    monkeypatch.setattr(seed_demo, "SessionLocal", pg_sessions)
    seed_demo.seed_demo()
    with pg_sessions() as session:
        vendor_id = session.scalar(select(Vendor.id).where(Vendor.company_name == "Moda Halı Bakım"))
        area = session.scalar(select(VendorServiceArea).where(VendorServiceArea.vendor_id == vendor_id))
        assert area is not None
        area.pickup_fee, area.is_active = Decimal("99"), False
        area_id = area.id
        session.commit()
    seed_demo.seed_demo()
    capsys.readouterr()
    with pg_sessions() as session:
        area = session.get(VendorServiceArea, area_id)
        assert area.pickup_fee == Decimal("99") and area.is_active is False
        assert session.scalar(select(func.count()).select_from(VendorServiceArea).where(VendorServiceArea.vendor_id == vendor_id)) == 1
