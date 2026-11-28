from uuid import uuid4

import pytest

from test_admin_orders_postgresql import admin  # noqa: F401
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


@pytest.mark.parametrize(("kind", "public_path", "table"), [
    ("carpets", "/api/carpet-types/", "carpet_types"),
    ("stains", "/api/evidence/stain-types", "stain_types"),
    ("extras", "/api/extra-services/", "extra_services"),
])
def test_admin_catalog_writes_and_deactivation_are_audited(admin, pg_booking, pg_client, kind, public_path, table):
    _, administrator = admin
    customer = headers(pg_booking["customer"], "customer")
    base = f"/api/admin/catalog/{kind}"
    suffix = uuid4().hex[:8]
    body = {"code": "test_" + suffix, "name": f"KIŞ {suffix}", "description": "Katalog denemesi"}
    if kind == "stains":
        body["requires_description"] = True
    assert pg_client.get(base).status_code == 401
    assert pg_client.post(base, headers=customer, json=body).status_code == 403
    if kind != "stains":
        assert pg_client.post(base, headers=administrator, json=body | {"requires_description": True}).status_code == 422
    created = checked(pg_client.post(base, headers=administrator, json=body), 201)
    record_id = created["id"]
    assert created["is_active"] is True
    assert created["requires_description"] is (True if kind == "stains" else None)
    assert pg_client.post(base, headers=administrator, json=body).status_code == 409
    public = checked(pg_client.get(public_path, headers=customer))
    assert record_id in {item["id"] for item in public}
    matches = checked(pg_client.get(base, headers=administrator, params={"q": "kış " + suffix, "is_active": True}))
    assert matches == {"items": [created], "has_more": False}

    edit = {"name": created["name"] + " yeni", "is_active": False}
    path = f"{base}/{record_id}"
    updated = checked(pg_client.put(path, headers=administrator, json=edit))
    assert updated["code"] == body["code"] and updated["requires_description"] == created["requires_description"]
    assert updated["description"] is None
    assert checked(pg_client.put(path, headers=administrator, json=edit)) == updated
    assert record_id not in {item["id"] for item in checked(pg_client.get(public_path, headers=customer))}
    history = checked(pg_client.get("/api/admin/audit-logs", headers=administrator, params={
        "resource_type": table, "resource_id": record_id,
    }))["items"]
    assert [row["action_type"] for row in history] == ["catalog_record_updated", "catalog_record_created"]
    assert history[0]["details"]["changed_fields"] == ["description", "is_active", "name"]


def test_admin_geography_preserves_identifiers(admin, pg_client):
    _, administrator = admin
    base = "/api/admin/locations"
    assert pg_client.post(base + "/cities", headers=administrator, json={"name": "İl", "plate_code": "00"}).status_code == 422
    city = checked(pg_client.post(base + "/cities", headers=administrator,
                                  json={"name": "Deneme İli", "plate_code": "81"}), 201)
    city_path = f"{base}/cities/{city['id']}"
    assert pg_client.put(city_path, headers=administrator, json={"name": "Yeni İl", "plate_code": "80"}).status_code == 422
    city = checked(pg_client.put(city_path, headers=administrator, json={"name": "Yeni İl"}))
    assert city["plate_code"] == "81"
    district = checked(pg_client.post(city_path + "/districts", headers=administrator, json={"name": "Merkez"}), 201)
    assert pg_client.post(city_path + "/districts", headers=administrator, json={"name": "merkez"}).status_code == 409
    district_path = f"{base}/districts/{district['id']}"
    renamed = checked(pg_client.put(district_path, headers=administrator, json={"name": "Yeni Merkez"}))
    assert renamed == district | {"name": "Yeni Merkez"}
    assert checked(pg_client.get(f"/api/locations/cities/{city['id']}/districts")) == [renamed]
