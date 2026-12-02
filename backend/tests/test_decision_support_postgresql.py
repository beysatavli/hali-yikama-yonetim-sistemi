import json
from base64 import b64decode
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from io import BytesIO

import httpx
import pytest
from PIL import Image
from sqlalchemy import func, select

from app.models.appointment import Appointment
from app.models.carpet_type import CarpetType
from app.models.evidence import CarpetDamage
from app.models.location import City, District
from app.models.order import Order
from app.models.order_address import OrderAddress
from app.models.order_item import OrderItem
from app.models.role import Role
from app.models.user import User
from app.models.vendor import Vendor
from app.models.vendor_service import VendorServiceModel
from app.models.vendor_time_slot import VendorTimeSlot
from app.services import carpet_analysis_provider, road_matrix_service
from app.services.order_policy_service import POLICY_VERSION
from test_admin_orders_postgresql import admin  # noqa: F401
from test_admin_reports_postgresql import freeze_report_clock
from test_appointments_postgresql import pg_booking, pg_client  # noqa: F401
from test_campaigns_postgresql import campaign_body, create_active
from test_evidence_postgresql import media_store, set_status, upload  # noqa: F401
from test_facility_quotes_postgresql import checked, facility  # noqa: F401
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers
from test_vendor_discovery_postgresql import discovery, ids  # noqa: F401


@pytest.mark.parametrize("provider", ["relay", "gemini"])
def test_photo_analysis_is_consent_bound_and_keeps_validated_history(
    admin, facility, media_store, pg_client, pg_sessions, monkeypatch, provider,
):
    customer = headers(facility["customer"], "customer")
    owner = headers(facility["owner"], "vendor_owner")
    courier = headers(facility["courier"], "courier")
    set_status(pg_sessions, facility, "pending")
    original = BytesIO()
    metadata = Image.Exif()
    metadata[270] = "private_original_description"
    Image.new("RGB", (8, 6), "red").save(original, format="JPEG", exif=metadata)
    photo = checked(upload(pg_client, facility, content=original.getvalue(), mime="image/jpeg",
                           filename="private-filename.jpg"), 201)
    order = f"/api/orders/{facility['order']}"
    path = f"/api/evidence/photos/{photo['id']}/analyses"
    consent = {"version": POLICY_VERSION, "decision": "granted"}
    model = "gemini-3.8-flash" if provider == "gemini" else "demo-findings"
    version = "gemini-v1/test-v1" if provider == "gemini" else "test-v1"
    calls = []

    def handle(request: httpx.Request):
        body = request.read()
        assert b"private_original_description" not in body and b"private-filename.jpg" not in body
        if provider == "gemini":
            assert request.url == f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            assert request.headers["x-goog-api-key"] == "isolated-gemini-key"
            assert "Authorization" not in request.headers
            image = json.loads(body)["contents"][0]["parts"][0]["inlineData"]
            photo_bytes = b64decode(image["data"], validate=True)
            assert image["mimeType"] == "image/jpeg" and photo_bytes.startswith(b"\xff\xd8")
            with Image.open(BytesIO(photo_bytes)) as sent:
                assert not sent.getexif()
        else:
            assert request.url.host == "analysis.example.test"
            assert request.headers["Authorization"] == "Bearer isolated-analysis-token"
            assert b"filename=\"carpet.jpg\"" in body and b"\xff\xd8" in body
        calls.append(body)
        if len(calls) == 1:
            findings = {"image_usable": True, "findings": [
                {"kind": "damage", "label": "Saçak", "confidence": 8},
            ]}
        else:
            findings = {"image_usable": True, "findings": [
                {"kind": "stain", "label": "Leke izi", "confidence": 0.82},
            ], "carpet_type": {"code": "shaggy", "label": "Shaggy", "confidence": 0.8},
                "texture": {"label": "Uzun havlı", "confidence": 0.9}}
        if provider == "gemini":
            return httpx.Response(200, json={"candidates": [{
                "finishReason": "STOP", "content": {"parts": [{"text": json.dumps(findings)}]},
            }]})
        return httpx.Response(200, json=findings)

    client = httpx.Client
    monkeypatch.setattr(carpet_analysis_provider.httpx, "Client",
                        lambda **kwargs: client(transport=httpx.MockTransport(handle), **kwargs))
    monkeypatch.setenv("CARPET_ANALYSIS_PROVIDER", provider)
    monkeypatch.setenv("CARPET_ANALYSIS_URL", "https://analysis.example.test/predict")
    monkeypatch.setenv("CARPET_ANALYSIS_TOKEN", "isolated-analysis-token")
    monkeypatch.setenv("GEMINI_API_KEY", "isolated-gemini-key")
    monkeypatch.setenv("CARPET_ANALYSIS_MODEL", model)
    monkeypatch.setenv("CARPET_ANALYSIS_MODEL_VERSION", "test-v1")

    assert pg_client.post(path).status_code == 401
    assert pg_client.post(path, headers=owner).status_code == 403
    assert pg_client.post(path, headers=courier).status_code == 404
    assert not calls
    assert pg_client.put(order + "/ai-consent", headers=customer, json=consent).status_code == 204
    assert checked(pg_client.get(order + "/policies", headers=customer))["ai_analysis"]["decision"] == "granted"
    failed = checked(pg_client.post(path, headers=owner), 201)
    assert failed["status"] == "failed" and failed["raw_result"] == {}
    response = pg_client.post(path, headers=customer)
    assert response.headers["cache-control"] == "private, no-store"
    result = checked(response, 201)
    assert result["status"] == "succeeded" and result["model_version"] == version
    assert result["raw_result"]["findings"][0]["label"] == "Leke izi"
    assert result["raw_result"]["carpet_type"]["code"] == "shaggy"
    assert result["raw_result"]["texture"]["label"] == "Uzun havlı"
    assert checked(pg_client.post(path, headers=owner)) == result
    assert len(calls) == 2
    with pg_sessions() as db:
        item = db.get(OrderItem, photo["order_item_id"])
        carpet_id = item.carpet_id
        old_measurements = (item.declared_length_m, item.declared_width_m)
        wool = db.scalar(select(CarpetType.id).where(CarpetType.code == "wool"))
        assert db.scalar(select(func.count()).select_from(CarpetDamage).where(
            CarpetDamage.order_item_id == photo["order_item_id"],
        )) == 0

    reference_image = f"/api/evidence/photos/{photo['id']}/analysis-image"
    assert pg_client.get(reference_image, headers=courier).status_code == 404
    preview = pg_client.get(reference_image, headers=customer)
    assert preview.status_code == 200 and preview.headers["content-type"] == "image/jpeg"
    with Image.open(BytesIO(preview.content)) as image:
        assert not image.getexif()

    def project(x, y):
        return {"x": 0.13 + (0.2 * x + 0.012 * y) / (1 + 0.11 * y),
                "y": 0.12 + (0.014 * x + 0.19 * y) / (1 + 0.11 * y)}

    def rectangle(x, y, width, length):
        return [project(x, y), project(x + width, y), project(x + width, y + length), project(x, y + length)]

    measurement_path = f"/api/evidence/photos/{photo['id']}/measurements/preview"
    data = {
        "reference_corners": rectangle(0.1, 0.1, 0.210, 0.297),
        "carpet_corners": rectangle(0.45, 0.25, 2.0, 3.0),
        "reference_width_m": 0.210, "reference_length_m": 0.297,
    }
    measurement = checked(pg_client.post(measurement_path, headers=customer, json=data))
    assert measurement == {"width_m": "2.000", "length_m": "3.000", "sqm": "6.000000"}
    invalid = data | {"reference_corners": data["reference_corners"][::-1]}
    assert pg_client.post(measurement_path, headers=customer, json=invalid).status_code == 422

    correction = f"{path}/{result['id']}/carpet-profile"
    body = {"carpet_type_id": wool, "texture": "Düzeltilmiş doku", "width_m": "2.000", "length_m": "3.050"}
    assert pg_client.put(correction, headers=owner, json=body).status_code == 403
    assert pg_client.put(correction, headers=customer, json={"width_m": "2.000"}).status_code == 422
    failed_correction = f"{path}/{failed['id']}/carpet-profile"
    assert pg_client.put(failed_correction, headers=customer, json=body).status_code == 409
    saved = checked(pg_client.put(correction, headers=customer, json=body))
    assert saved["id"] == carpet_id and saved["carpet_type_id"] == wool
    assert saved["texture"] == body["texture"] and saved["sqm"] == 6.1
    assert checked(pg_client.get(f"/api/carpets/{carpet_id}", headers=customer)) == saved
    with pg_sessions() as db:
        item = db.get(OrderItem, photo["order_item_id"])
        assert (item.declared_length_m, item.declared_width_m) == old_measurements

    assert pg_client.put(order + "/ai-consent", headers=customer, json=consent | {
        "decision": "withdrawn",
    }).status_code == 204
    assert pg_client.post(path, headers=owner).status_code == 403
    assert pg_client.put(correction, headers=customer, json=body).status_code == 403
    assert checked(pg_client.get(path, headers=owner, params={"limit": 1})) == {"items": [result], "has_more": True}
    assert checked(pg_client.get(path, headers=owner, params={"offset": 1}))["items"] == [failed]
    assert pg_client.get(path, headers=courier).status_code == 404
    assert len(calls) == 2

    _, administrator = admin
    timeline = f"/api/admin/orders/{facility['order']}/timeline"
    assert pg_client.get(timeline, headers=owner).status_code == 403
    events = checked(pg_client.get(timeline, headers=administrator))["items"]
    analyses = [event for event in events if event["kind"] == "ai_analysis"]
    assert [(event["status"], event["event_id"]) for event in analyses] == [
        ("succeeded", result["id"]), ("failed", failed["id"]),
    ]
    assert analyses[0]["reference_id"] == photo["id"]
    assert analyses[0]["order_item_id"] == photo["order_item_id"]
    assert analyses[0]["details"] == {
        "model_name": model, "model_version": version, "result": result["raw_result"],
    }
    assert analyses[1]["details"]["result"] is None
    other_events = checked(pg_client.get(f"/api/admin/orders/{facility['orders'][1]}/timeline",
                                         headers=administrator))["items"]
    assert all(event["kind"] != "ai_analysis" for event in other_events)


def test_recommendations_use_real_coverage_active_tariffs_and_pickup_slots(discovery, pg_client, pg_sessions):
    path = "/api/vendors/recommendations"
    primary, secondary = discovery["vendor"], discovery["second_vendor"]
    params = {"district_id": discovery["districts"][0], "carpet_type_id": discovery["type"]}
    assert pg_client.get(path).status_code == 422
    assert ids(checked(pg_client.get(path, params=params))) == [primary, secondary]
    assert ids(checked(pg_client.get(path, params={"district_id": discovery["districts"][2]}))) == [secondary]
    with pg_sessions.begin() as db:
        db.get(VendorTimeSlot, discovery["slot"]).is_active = False
    page = checked(pg_client.get(path, params=params | {"limit": 1}))
    assert ids(page) == [primary] and page["has_more"]
    assert page["items"][0]["price_per_sqm"] == 50
    assert ids(checked(pg_client.get(path, params=params | {"offset": 1}))) == [secondary]


def test_recommendations_rank_by_private_address_distance_and_real_vacancies(discovery, pg_client, pg_sessions):
    primary, secondary = discovery["vendor"], discovery["second_vendor"]
    owner = headers(discovery["owner"], "vendor_owner")
    second_owner = headers(discovery["second_owner"], "vendor_owner")
    with pg_sessions.begin() as db:
        customer_id = db.get(Appointment, discovery["appointments"][0]).requested_by
        other_user = db.get(User, discovery["second_owner"])
        other_user.roles.append(db.scalar(select(Role).where(Role.code == "customer")))
        first_slot = db.get(VendorTimeSlot, discovery["slot"])
        starts_at, ends_at = first_slot.starts_at, first_slot.ends_at
        second_vendor = db.get(Vendor, secondary)
        second_vendor.estimated_service_days = db.get(Vendor, primary).estimated_service_days
        db.scalar(select(VendorServiceModel).where(VendorServiceModel.vendor_id == secondary)).price_per_sqm = Decimal("50")
        near_slot = VendorTimeSlot(vendor_id=secondary, slot_type="pickup", starts_at=starts_at,
                                   ends_at=ends_at, max_appointments=3)
        db.add_all([
            near_slot,
            VendorTimeSlot(vendor_id=secondary, slot_type="pickup", starts_at=starts_at + timedelta(days=8),
                           ends_at=ends_at + timedelta(days=8), max_appointments=100),
            VendorTimeSlot(vendor_id=secondary, slot_type="delivery", starts_at=starts_at,
                           ends_at=ends_at, max_appointments=100),
        ])
        db.flush()
        near_slot_id = near_slot.id
    customer = headers(customer_id, "customer")
    district = discovery["districts"][0]
    address = checked(pg_client.post("/api/addresses", headers=customer, json={
        "district_id": district, "title": "Ev", "recipient_name": "Test müşteri",
        "recipient_phone": "5550000000", "neighborhood": "Moda", "address_line": "Test Sokak No 1",
        "latitude": "41", "longitude": "29",
    }), 201)
    endpoint = f"/api/vendors/{primary}/facility-location"
    assert pg_client.get(endpoint, headers=customer).status_code == 403
    assert pg_client.put(endpoint, headers=second_owner, json={"latitude": 41, "longitude": 29}).status_code == 403
    assert pg_client.put(endpoint, headers=owner, json={"latitude": 91, "longitude": 29}).status_code == 422
    assert pg_client.put(endpoint, headers=owner, json={"latitude": 42, "longitude": None}).status_code == 422
    assert checked(pg_client.get(endpoint, headers=owner)) is None
    checked(pg_client.put(endpoint, headers=owner, json={"latitude": 42, "longitude": 29}))
    assert Decimal(checked(pg_client.get(endpoint, headers=owner))["latitude"]) == 42
    second_endpoint = f"/api/vendors/{secondary}/facility-location"
    checked(pg_client.put(second_endpoint, headers=second_owner, json={"latitude": "41.01", "longitude": "29"}))

    path = "/api/vendors/recommendations"
    query = {"district_id": district, "carpet_type_id": discovery["type"]}
    district_only = checked(pg_client.get(path, params=query))
    assert ids(district_only) == [primary, secondary]
    assert all(item["distance_km"] is None and item["remaining_pickup_capacity_7d"] == 3
               for item in district_only["items"])
    payload = {"address_id": address["id"], "carpet_type_id": discovery["type"]}
    assert pg_client.post(path, json=payload).status_code == 401
    assert pg_client.post(path, headers=second_owner, json=payload).status_code == 403
    other_customer = headers(discovery["second_owner"], "customer")
    assert pg_client.post(path, headers=other_customer, json=payload).status_code == 404
    assert pg_client.post(path, headers=customer, json=payload | {"district_id": discovery["districts"][1]}).status_code == 422
    assert pg_client.post(path, headers=customer, json=payload | {"address_id": 2**63 - 1}).status_code == 404
    response = pg_client.post(path, headers=customer, json=payload)
    assert response.headers["Cache-Control"] == "private, no-store"
    recommendation = checked(response)
    assert ids(recommendation) == [secondary, primary]
    near, far = recommendation["items"]
    assert (near["distance_km"], far["distance_km"]) == (1.1, 111.2)
    assert near["recommendation_score"] > far["recommendation_score"]
    assert all("latitude" not in item and "longitude" not in item for item in recommendation["items"])
    page = checked(pg_client.post(path, headers=customer, json=payload | {"limit": 1, "offset": 1}))
    assert ids(page) == [primary]
    assert page["items"][0]["recommendation_score"] == far["recommendation_score"]

    with pg_sessions.begin() as db:
        db.get(VendorTimeSlot, near_slot_id).max_appointments = 8
        db.get(Appointment, discovery["appointments"][0]).status = "cancelled"
    updated = checked(pg_client.get(path, params=query))
    assert ids(updated) == [secondary, primary]
    assert updated["items"][0]["remaining_pickup_capacity_7d"] == 8
    assert updated["items"][1]["remaining_pickup_capacity_7d"] == 4
    limited = query | {"q": discovery["prefix"] + " A", "max_price_per_sqm": 50, "available_pickup": True}
    assert ids(checked(pg_client.get(path, params=limited))) == [primary]
    cleared = checked(pg_client.put(second_endpoint, headers=second_owner, json={"latitude": None, "longitude": None}))
    assert cleared is None
    updated = checked(pg_client.post(path, headers=customer, json=payload))
    assert next(item for item in updated["items"] if item["id"] == secondary)["distance_km"] is None


def test_comparison_applies_the_same_area_and_fees_to_selected_vendors(discovery, pg_client, pg_sessions):
    primary, secondary = discovery["vendor"], discovery["second_vendor"]
    owner = headers(discovery["owner"], "vendor_owner")
    campaign_path = f"/api/vendors/{primary}/campaigns"
    public_campaign = create_active(pg_client, campaign_path, owner, campaign_body())
    create_active(pg_client, campaign_path, owner, campaign_body(campaign_code="COMPARE-HIDDEN"))
    path = "/api/vendors/compare"
    params = {
        "vendor_ids": [secondary, primary, 2**63 - 1], "district_id": discovery["districts"][0],
        "carpet_type_id": discovery["type"], "area_sqm": "1.2345",
    }
    assert pg_client.get(path, params=params | {"vendor_ids": [primary, primary]}).status_code == 422
    assert pg_client.get(path, params=params | {"vendor_ids": [primary]}).status_code == 422
    assert pg_client.get(path, params=params | {"area_sqm": "0.0000001"}).status_code == 422
    assert pg_client.get(path, params=params | {"district_id": 2**63 - 1}).status_code == 404
    assert pg_client.get(path, params=params | {"carpet_type_id": 2**63 - 1}).status_code == 404

    result = checked(pg_client.get(path, params=params))
    assert result["currency"] == "TRY" and result["unavailable_vendor_ids"] == [2**63 - 1]
    expensive, cheaper = result["items"]
    assert (expensive["vendor_id"], cheaper["vendor_id"]) == (secondary, primary)
    assert (expensive["estimated_total_amount"], cheaper["estimated_total_amount"]) == ("128.76", "91.73")
    assert (cheaper["pickup_fee"], cheaper["delivery_fee"]) == ("10.00", "20.00")
    assert cheaper["below_minimum"] and cheaper["minimum_order_amount"] == "100.00"
    assert cheaper["estimated_service_days"] == 3 and cheaper["next_available_pickup"] is not None
    assert cheaper["review_count"] == 0 and cheaper["average_rating"] is None
    assert [campaign["id"] for campaign in cheaper["campaigns"]] == [public_campaign["id"]]
    assert cheaper["campaigns"][0]["discount_value"] == "10.00"

    different_district = params | {"district_id": discovery["districts"][1], "vendor_ids": [primary, secondary]}
    reevaluated = checked(pg_client.get(path, params=different_district))
    assert [item["vendor_id"] for item in reevaluated["items"]] == [primary]
    assert reevaluated["unavailable_vendor_ids"] == [secondary]


def test_forecast_counts_local_days_and_distinguishes_no_history(admin, pg_booking, pg_sessions, pg_client, monkeypatch):
    _, manager = admin
    customer_id, vendor_id = pg_booking["customer"], pg_booking["vendor"]
    path = "/api/admin/reports/demand-forecast"
    freeze_report_clock(monkeypatch, datetime(2026, 11, 23, 12, tzinfo=timezone.utc))
    with pg_sessions.begin() as db:
        for order_id in pg_booking["orders"]:
            db.get(Order, order_id).created_at = datetime(2025, 1, 1, tzinfo=timezone.utc)
    assert pg_client.get(path, headers=headers(customer_id, "customer")).status_code == 403
    params = {"days": 1, "vendor_id": vendor_id}
    empty, = checked(pg_client.get(path, headers=manager, params=params))["items"]
    assert empty["expected_order_count"] is None and empty["historical_days"] == 0
    with pg_sessions.begin() as db:
        for day in (2, 2, 16, 23):
            db.add(Order(customer_id=customer_id, vendor_id=vendor_id,
                         created_at=datetime(2026, 11, day, 21, tzinfo=timezone.utc)))
    forecast = checked(pg_client.get(path, headers=manager, params=params))
    assert forecast["history_start"] == "2026-11-03"
    assert forecast["history_end_exclusive"] == "2026-11-23"
    assert forecast["items"] == [{"date": "2026-11-24", "expected_order_count": 1.0, "historical_days": 3}]


def test_forecast_by_pickup_district_and_prediction_season(admin, pg_booking, pg_sessions, pg_client, monkeypatch):
    _, manager = admin
    path = "/api/admin/reports/demand-forecast"
    freeze_report_clock(monkeypatch, datetime(2026, 11, 30, 12, tzinfo=timezone.utc))
    customer_id, vendor_id = pg_booking["customer"], pg_booking["vendor"]
    with pg_sessions.begin() as db:
        cities = {}
        for plate, name in (("34", "İstanbul"), ("06", "Ankara")):
            city = db.scalar(select(City).where(City.plate_code == plate))
            if city is None:
                city = City(name=name, plate_code=plate)
                db.add(city)
                db.flush()
            cities[plate] = city.id
        district = District(city_id=cities["34"], name="Işıklı")
        empty_district = District(city_id=cities["34"], name="Boş İlçe")
        db.add_all([district, empty_district])
        db.flush()
        district_id, empty_id = district.id, empty_district.id

        for at, city, place, kind, count in (
            (datetime(2025, 12, 1, 21, tzinfo=timezone.utc), "İSTANBUL", " IŞIKLI ", "pickup", 2),
            (datetime(2026, 11, 23, 21, tzinfo=timezone.utc), "İstanbul", "Işıklı", "pickup", 3),
            (datetime(2026, 11, 23, 21, tzinfo=timezone.utc), "Ankara", "Işıklı", "pickup", 1),
            (datetime(2026, 11, 23, 21, tzinfo=timezone.utc), "İstanbul", "Başka İlçe", "pickup", 1),
            (datetime(2026, 11, 16, 21, tzinfo=timezone.utc), "İstanbul", "Işıklı", "delivery", 1),
        ):
            for _ in range(count):
                order = Order(customer_id=customer_id, vendor_id=vendor_id, created_at=at)
                order.addresses.append(OrderAddress(
                    address_type=kind, recipient_name="Test müşteri", recipient_phone="5550000000",
                    city_name=city, district_name=place, neighborhood="Mahalle", address_line="Test Sokak No 1",
                ))
                db.add(order)

    params = {"days": 1, "vendor_id": vendor_id, "district_id": district_id}
    assert pg_client.get(path, headers=manager, params=params | {"district_id": 2**63 - 1}).status_code == 404
    recent = checked(pg_client.get(path, headers=manager, params=params))
    assert recent["mode"] == "recent" and recent["district_id"] == district_id
    assert recent["history_start"] == "2026-11-24"
    assert recent["items"] == [{"date": "2026-12-01", "expected_order_count": 3.0, "historical_days": 1}]
    seasonal = checked(pg_client.get(path, headers=manager, params=params | {"mode": "seasonal"}))
    assert seasonal["mode"] == "seasonal" and seasonal["history_start"] == "2025-12-02"
    assert seasonal["items"] == [{"date": "2026-12-01", "expected_order_count": 0.15, "historical_days": 13}]
    empty = checked(pg_client.get(path, headers=manager, params=params | {"district_id": empty_id}))
    assert empty["history_start"] is None and empty["items"][0]["expected_order_count"] is None


def test_route_preview_preserves_windows_and_reports_unusable_stops(pg_logistics, pg_sessions, pg_client):
    owner = headers(pg_logistics["owner"], "vendor_owner")
    courier = headers(pg_logistics["courier"], "courier")
    first, second = pg_logistics["appointments"]
    with pg_sessions.begin() as db:
        a, b = db.get(Appointment, first), db.get(Appointment, second)
        slot = db.get(VendorTimeSlot, a.time_slot_id)
        starts_at, ends_at = slot.starts_at, slot.ends_at
        near, far = db.get(OrderAddress, a.address_id), db.get(OrderAddress, b.address_id)
        near.latitude, near.longitude = 41, 29
        far.latitude, far.longitude = 41, 29.01
        far_id = far.id
    body = {"appointment_ids": [second, first], "starts_at": starts_at.isoformat(),
            "origin": {"latitude": 41, "longitude": 29}}
    path = f"/api/vendors/{pg_logistics['vendor']}/route-plan"
    assert pg_client.post(path, headers=courier, json=body).status_code == 403
    assert pg_client.post(path, headers=owner, json=body | {"appointment_ids": [first, first]}).status_code == 422
    assert pg_client.post(path, headers=owner, json=body | {"appointment_ids": [first, 2**63 - 1]}).status_code == 404
    plan = checked(pg_client.post(path, headers=owner, json=body))
    assert plan["unplanned"] == [] and plan["total_distance_km"] > 0
    assert [stop["appointment_id"] for stop in plan["stops"]] == [first, second]
    assert all(starts_at <= datetime.fromisoformat(stop["starts_at"])
               < datetime.fromisoformat(stop["ends_at"]) <= ends_at for stop in plan["stops"])
    with pg_sessions.begin() as db:
        far = db.get(OrderAddress, far_id)
        far.latitude = far.longitude = None
    plan = checked(pg_client.post(path, headers=owner, json=body | {"starts_at": ends_at.isoformat()}))
    assert plan["stops"] == []
    assert {stop["appointment_id"]: stop["reason"] for stop in plan["unplanned"]} == {
        first: "time_window_unreachable", second: "missing_coordinates",
    }


def test_road_preview_uses_driving_times_and_does_not_invent_missing_routes(pg_logistics, pg_sessions, pg_client, monkeypatch):
    owner = headers(pg_logistics["owner"], "vendor_owner")
    first, second = pg_logistics["appointments"]
    with pg_sessions.begin() as db:
        a, b = db.get(Appointment, first), db.get(Appointment, second)
        starts_at = db.get(VendorTimeSlot, a.time_slot_id).starts_at
        near, far = db.get(OrderAddress, a.address_id), db.get(OrderAddress, b.address_id)
        near.latitude, near.longitude = 41, 29
        far.latitude, far.longitude = 41, 29.01
    body = {"appointment_ids": [first, second], "starts_at": starts_at.isoformat(),
            "origin": {"latitude": 41, "longitude": 29}, "travel_mode": "road"}
    path = f"/api/vendors/{pg_logistics['vendor']}/route-plan"
    monkeypatch.delenv("ROUTING_OSRM_URL", raising=False)
    assert pg_client.post(path, headers=owner, json=body).status_code == 503
    monkeypatch.setenv("ROUTING_OSRM_URL", "https://routing.example.test")
    calls = []

    def handler(request):
        calls.append(request.url.path)
        return httpx.Response(200, json={
            "code": "Ok",
            "durations": [[0, 1200, 240], [1200, 0, 600], [240, None, 0]],
            "distances": [[0, 13000, 2000], [13000, 0, 5000], [2000, None, 0]],
        })

    client = httpx.Client
    monkeypatch.setattr(road_matrix_service.httpx, "Client",
                        lambda **kwargs: client(transport=httpx.MockTransport(handler), **kwargs))
    assert pg_client.post(path, headers=headers(pg_logistics["courier"], "courier"), json=body).status_code == 403
    assert calls == []
    plan = checked(pg_client.post(path, headers=owner, json=body))
    assert len(calls) == 1
    assert plan["method"] == "earliest_completion_road" and plan["total_distance_km"] == 2
    assert [stop["appointment_id"] for stop in plan["stops"]] == [second]
    assert plan["stops"][0]["travel_minutes"] == 4 and plan["stops"][0]["traffic_applied"] is None
    assert plan["unplanned"] == [{"appointment_id": first, "reason": "road_route_unavailable"}]


def test_traffic_preview_preserves_provider_fallback_and_reference(pg_logistics, pg_sessions, pg_client, monkeypatch):
    owner = headers(pg_logistics["owner"], "vendor_owner")
    first, second = pg_logistics["appointments"]
    with pg_sessions.begin() as db:
        a, b = db.get(Appointment, first), db.get(Appointment, second)
        starts_at = db.get(VendorTimeSlot, a.time_slot_id).starts_at
        near, far = db.get(OrderAddress, a.address_id), db.get(OrderAddress, b.address_id)
        near.latitude, near.longitude = 41, 29.01
        far.latitude, far.longitude = 41, 29.02
    body = {"appointment_ids": [first, second], "starts_at": starts_at.isoformat(),
            "origin": {"latitude": 41, "longitude": 29}, "travel_mode": "traffic"}
    path = f"/api/vendors/{pg_logistics['vendor']}/route-plan"
    monkeypatch.delenv("ROUTING_GOOGLE_API_KEY", raising=False)
    assert pg_client.post(path, headers=owner, json=body).status_code == 503
    monkeypatch.setenv("ROUTING_GOOGLE_API_KEY", "provider-test-only")

    def handler(request):
        assert request.url.host == "routes.googleapis.com"
        return httpx.Response(200, json=[
            {"originIndex": i, "destinationIndex": j, "condition": "ROUTE_EXISTS",
             "distanceMeters": 1000, "duration": f"{(j + 1) * 60}s",
             **({"fallbackInfo": {"reason": "SERVER_ERROR"}} if j == 2 else {})}
            for i in range(3) for j in range(3)
        ])

    client = httpx.Client
    monkeypatch.setattr(road_matrix_service.httpx, "Client",
                        lambda **kwargs: client(transport=httpx.MockTransport(handler), **kwargs))
    plan = checked(pg_client.post(path, headers=owner, json=body))
    assert plan["method"] == "earliest_completion_traffic"
    assert datetime.fromisoformat(plan["traffic_reference_at"]) == starts_at
    assert plan["unplanned"] == []
    assert [(stop["appointment_id"], stop["traffic_applied"], stop["travel_minutes"]) for stop in plan["stops"]] == [
        (first, True, 2), (second, False, 3),
    ]
