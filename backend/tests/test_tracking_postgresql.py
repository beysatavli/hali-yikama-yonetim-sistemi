"""Gamze SQL 01–44 ile halı kimliği, pasaport ve arşiv sözleşmeleri."""
from datetime import datetime, timezone
from io import BytesIO
from uuid import uuid4

from PIL import Image
import pytest
from sqlalchemy import inspect as inspect_database, select

from app.models.appointment import Appointment
from app.models.carpet import Carpet
from app.models.carpet_inspection import CarpetInspection
from app.models.extra_service import ExtraService
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.order_item_extra_service import OrderItemExtraService
from app.models.quote import Quote
from app.models.quote_decision import QuoteDecision
from app.models.quote_item import QuoteItem
from app.models.role import Role
from app.models.stain_type import StainType
from app.models.transport_task import TransportTask, TransportTaskStatusHistory
from app.models.user import User
from app.models.vendor import Vendor
from app.models.vendor_staff import VendorStaffRole
from app.services.carpet_service import CarpetService
from app.services.appointment_service import AppointmentService
from app.services.order_service import OrderService
from app.services.transport_task_service import TransportTaskService
from test_appointments_postgresql import pg_booking, pg_client, race  # noqa: F401
from test_evidence_postgresql import image_bytes, media_store, offer, upload  # noqa: F401
from test_facility_quotes_postgresql import checked, draft, facility, inspect, line, send  # noqa: F401
from test_payments_postgresql import apply, begin, bind, decide_quote, provider_result
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


def carpet_data(pg_sessions, data):
    with pg_sessions() as session:
        return session.get(OrderItem, data["items"][0]).carpet_id


def order_data(data, carpet_id):
    address = {
        "recipient_name": "Test Müşteri", "recipient_phone": "5550000000",
        "city_name": "İstanbul", "district_name": "Kadıköy", "neighborhood": "Moda",
        "address_line": "Test Sokak No 1",
    }
    return {"vendor_id": data["vendor"], "pickup_address": address, "delivery_address": address,
            "items": [{"carpet_id": carpet_id}]}


def test_tracking_qr_and_code_resolve_the_same_order_item(facility, pg_sessions, pg_client):
    data, client = facility, pg_client
    customer = headers(data["customer"], "customer")
    path = f"/api/order-items/{data['items'][0]}"
    tracked = checked(client.get(path + "/tracking", headers=customer))
    assert tracked["order_item_id"] == data["items"][0]
    assert tracked["order_id"] == data["order"]
    assert tracked["status"] == "picked_up"
    assert tracked["qr_payload"] == f"hali-yikama:order-item:{tracked['tracking_code']}"
    assert checked(client.get(f"/api/order-items/by-code/{tracked['tracking_code']}", headers=customer)) == tracked
    png = client.get(path + "/qr", headers=customer)
    assert png.status_code == 200 and png.headers["content-type"] == "image/png"
    assert png.headers["cache-control"] == "private, no-store"
    with Image.open(BytesIO(png.content)) as image:
        assert image.format == "PNG" and image.width == image.height
        assert image.width > 100
    assert client.get(path + "/qr").status_code == 401
    assert client.get("/api/order-items/by-code/not-a-uuid", headers=customer).status_code == 422
    assert client.get(f"/api/order-items/by-code/{uuid4()}", headers=customer).status_code == 404


def test_facility_scan_returns_only_the_matched_carpet_and_rejects_other_firm(
    facility, pg_sessions, pg_client, media_store,
):
    data, client = facility, pg_client
    first_item, second_item = data["items"]
    owner = headers(data["owner"], "vendor_owner")
    customer = headers(data["customer"], "customer")
    with pg_sessions.begin() as session:
        stain_type = session.scalar(select(StainType.id).where(StainType.code == "coffee"))
        requested = session.scalar(select(ExtraService.id).where(ExtraService.code == "odor_removal"))
        accepted = session.scalar(select(ExtraService.id).where(ExtraService.code == "antibacterial_wash"))
        session.add(OrderItemExtraService(order_item_id=first_item, extra_service_id=requested,
                                          customer_note="Koku kontrol edilsin"))
        other_owner = User(full_name="Başka Firma Sahibi", phone_number=uuid4().hex[:20], password_hash="unused")
        session.add(other_owner)
        session.flush()
        other_id = other_owner.id
        session.add(Vendor(owner_user_id=other_id, company_name="Başka Test Firması",
                           phone_number="5550000000", status="approved", reviewed_by=data["owner"],
                           reviewed_at=datetime.now(timezone.utc)))
        customer_name = session.get(User, data["customer"]).full_name

    first_tracking = checked(client.get(f"/api/order-items/{first_item}/tracking", headers=owner))
    second_tracking = checked(client.get(f"/api/order-items/{second_item}/tracking", headers=owner))
    assert first_tracking["tracking_code"] != second_tracking["tracking_code"]
    first_url = f"/api/order-items/by-code/{first_tracking['tracking_code']}"
    second_url = f"/api/order-items/by-code/{second_tracking['tracking_code']}"
    before_control = checked(client.get(first_url, headers=owner))["facility"]
    assert before_control["inspection"] is None
    assert before_control["carpet_type_name"]
    assert before_control["accepted_quote_id"] is None
    assert before_control["accepted_extra_services"] == []

    inspections = inspect(client, data)
    photo = checked(upload(client, data, data["owner"], phase="inspection", inspection_id=inspections[0]["id"]), 201)
    stain = checked(client.post(f"/api/evidence/order-item/{first_item}/stains", headers=owner, json={
        "inspection_id": inspections[0]["id"], "stain_type_id": stain_type, "quantity": 2,
    }), 201)

    quote = draft(client, data)
    for inspection in inspections:
        checked(line(client, data, quote, inspection), 201)
    checked(line(client, data, quote, inspections[0], line_type="extra_service", extra_service_id=accepted,
                 pricing_unit="per_carpet", quantity=1, unit_price="20.00", description="Onaylı ek işlem"), 201)
    checked(send(client, data, quote))
    checked(client.post(f"/api/quotes/{quote['id']}/decision", headers=customer, json={"decision": "accepted"}))

    first_response = client.get(first_url, headers=owner)
    first = checked(first_response)
    second = checked(client.get(second_url, headers=owner))
    assert first_response.headers["cache-control"] == "private, no-store"
    assert first["order_item_id"] == first_item and second["order_item_id"] == second_item
    assert first["declared_name"] == "Salon" and second["declared_name"] == "Koridor"
    assert first["status"] == second["status"] == "awaiting_payment"
    assert first["facility"]["customer_name"] == customer_name
    assert first["facility"]["inspection"] == inspections[0]
    assert second["facility"]["inspection"] == inspections[1]
    assert first["facility"]["requested_extra_services"] == [{
        "extra_service_id": requested, "name": "Koku giderme", "customer_note": "Koku kontrol edilsin",
    }]
    assert first["facility"]["accepted_quote_id"] == quote["id"]
    accepted_line, = first["facility"]["accepted_extra_services"]
    assert (accepted_line["extra_service_id"], accepted_line["description"], accepted_line["quantity"]) == (
        accepted, "Onaylı ek işlem", 1,
    )
    assert first["facility"]["evidence"]["stains"][0]["id"] == stain["id"]
    assert first["facility"]["evidence"]["stains"][0]["stain_type_name"] == "Kahve"
    assert first["facility"]["evidence"]["photos"][0]["content_url"] == photo["content_url"]
    assert second["facility"]["requested_extra_services"] == second["facility"]["accepted_extra_services"] == []
    assert all(entries == [] for entries in second["facility"]["evidence"].values())
    assert "facility" not in checked(client.get(first_url, headers=customer))

    other = headers(other_id, "vendor_owner")
    for url in (first_url, second_url, photo["content_url"]):
        assert client.get(url, headers=other).status_code == 404
    assert client.get(photo["content_url"], headers=owner).content == image_bytes()


def test_tracking_foreign_user_and_unassigned_courier_are_rejected(facility, pg_client):
    data, client = facility, pg_client
    path = f"/api/order-items/{data['items'][0]}"
    tracked = checked(client.get(path + "/tracking", headers=headers(data["owner"], "vendor_owner")))
    for endpoint in [path + "/tracking", path + "/qr", f"/api/order-items/by-code/{tracked['tracking_code']}"]:
        assert client.get(endpoint, headers=headers(data["courier"], "vendor_owner")).status_code == 404


def test_only_assigned_active_courier_can_scan(facility, pg_sessions, pg_client):
    data, client = facility, pg_client
    with pg_sessions() as session:
        session.get(Order, data["order"]).status = "pickup_scheduled"
        session.commit()
        appointment = AppointmentService.create_appointment(session, data["customer"], {
            "order_id": data["order"], "appointment_type": "pickup", "time_slot_id": data["slot"],
        })
        appointment_id = appointment.id
        AppointmentService.update_status(session, data["owner"], appointment_id, "confirmed")
        task = TransportTaskService.create_task(session, data["owner"], {
            "appointment_id": appointment_id, "staff_id": data["staff"], "vehicle_id": data["vehicle"],
        })
        task_id = task.id
    path = f"/api/order-items/{data['items'][0]}/tracking"
    courier = headers(data["courier"], "courier")
    tracked = checked(client.get(path, headers=courier))
    assert checked(client.get(f"/api/order-items/by-code/{tracked['tracking_code']}", headers=courier)) == tracked
    with pg_sessions() as session:
        TransportTaskService.update_status(session, data["owner"], task_id, "cancelled")
    assert client.get(path, headers=courier).status_code == 404
    with pg_sessions() as session:
        replacement = TransportTaskService.create_task(session, data["owner"], {
            "appointment_id": appointment_id, "staff_id": data["staff"], "vehicle_id": data["vehicle"],
        })
        for status in ["in_progress", "completed"]:
            TransportTaskService.update_status(session, data["courier"], replacement.id, status)
    assert client.get(path, headers=courier).status_code == 200
    carpet_id = carpet_data(pg_sessions, data)
    passport = checked(client.get(f"/api/carpets/{carpet_id}/passport", headers=headers(data["customer"], "customer")))
    tasks = passport["history"][0]["transport_tasks"]
    assert [task["status"] for task in tasks] == ["cancelled", "completed"]
    assert [row["new_status"] for row in tasks[1]["history"]] == ["assigned", "in_progress", "completed"]


def test_revoked_staff_and_inactive_customer_lose_tracking_access(facility, pg_sessions, pg_client):
    data, client = facility, pg_client
    path = f"/api/order-items/{data['items'][0]}/tracking"
    with pg_sessions() as session:
        role = VendorStaffRole(staff_id=data["staff"], role_code="quality_control", assigned_by=data["owner"])
        session.add(role)
        session.commit()
        role_id = role.id
    staff_headers = headers(data["courier"], "quality_control")
    assert client.get(path, headers=staff_headers).status_code == 200
    with pg_sessions() as session:
        role = session.get(VendorStaffRole, role_id)
        role.revoked_at = datetime.now(timezone.utc)
        role.revoked_by = data["owner"]
        session.get(User, data["customer"]).is_active = False
        session.commit()
    assert client.get(path, headers=staff_headers).status_code == 404
    assert client.get(path, headers=headers(data["customer"], "customer")).status_code == 403


def test_passport_preserves_declared_snapshot_and_control_quote_evidence(
    facility, pg_sessions, pg_client, media_store,
):
    data, client = facility, pg_client
    inspections = inspect(client, data)
    photo = checked(upload(client, data, data["owner"], phase="inspection", inspection_id=inspections[0]["id"]), 201)
    quote = offer(client, data, inspections)
    customer = headers(data["customer"], "customer")
    checked(client.post(f"/api/quotes/{quote['id']}/decision", headers=customer, json={"decision": "accepted"}))
    carpet_id = carpet_data(pg_sessions, data)
    changed = client.put(f"/api/carpets/{carpet_id}", headers=customer, json={
        "name": "Yeni ad", "carpet_type_id": data["type"], "length_m": 4, "width_m": 5,
    })
    assert changed.status_code == 200, changed.text
    passport = checked(client.get(f"/api/carpets/{carpet_id}/passport", headers=customer))
    assert passport["carpet"]["name"] == "Yeni ad"
    assert passport["carpet"]["sqm"] == 20
    history = passport["history"][0]
    assert history["declared_name"] == "Salon"
    assert float(history["declared_sqm"]) == 6
    assert history["inspections"][0]["sqm"] == 6.3
    assert history["photos"][0]["id"] == photo["id"]
    price = history["quotes"][0]
    assert price["order_total_amount"] == 447.3
    assert price["carpet_total_amount"] == 223.65
    assert len(price["items"]) == 1 and price["items"][0]["order_item_id"] == data["items"][0]
    assert price["decision"]["decision"] == "accepted"
    assert price["evidence_url"] == f"/api/evidence/quote/{quote['id']}"
    assert passport["has_more"] is False


def test_passport_lists_only_verified_order_payments(facility, pg_sessions, pg_client):
    data, client = facility, pg_client
    customer = headers(data["customer"], "customer")
    decide_quote(client, data)
    carpet_id = carpet_data(pg_sessions, data)
    path = f"/api/carpets/{carpet_id}/passport"
    failed = bind(pg_sessions, begin(pg_sessions, data))
    apply(pg_sessions, provider_result(failed, status="failed"))
    successful = bind(pg_sessions, begin(pg_sessions, data))
    assert checked(client.get(path, headers=customer))["history"][0]["order_payments"] == []

    apply(pg_sessions, provider_result(successful))
    response = client.get(path, headers=customer)
    assert response.headers["cache-control"] == "private, no-store"
    payment = checked(client.get(f"/api/orders/{data['order']}/payment", headers=customer))
    assert payment["status"] == "succeeded"
    assert checked(response)["history"][0]["order_payments"] == [payment]


def test_passport_is_customer_private_and_empty_history_is_supported(facility, pg_sessions, pg_client):
    data, client = facility, pg_client
    carpet_id = carpet_data(pg_sessions, data)
    path = f"/api/carpets/{carpet_id}/passport"
    assert client.get(path).status_code == 401
    assert client.get(path, headers=headers(data["courier"], "courier")).status_code == 403
    with pg_sessions() as session:
        foreign = User(full_name="Başka Müşteri", phone_number=uuid4().hex[:20], password_hash="unused")
        foreign.roles.append(session.scalar(select(Role).where(Role.code == "customer")))
        unused = Carpet(customer_id=data["customer"], name="Yeni Halı")
        session.add_all([foreign, unused])
        session.commit()
        foreign_id, unused_id = foreign.id, unused.id
    assert client.get(path, headers=headers(foreign_id, "customer")).status_code == 404
    assert client.patch(f"/api/carpets/{carpet_id}/active", headers=headers(foreign_id, "customer"),
                        json={"is_active": False}).status_code == 404
    assert client.get(f"/api/carpets/{unused_id}/passport", headers=headers(data["customer"], "customer")).json()["history"] == []


def test_passport_pagination_has_stable_distinct_orders(facility, pg_sessions, pg_client):
    data, client = facility, pg_client
    carpet_id = carpet_data(pg_sessions, data)
    with pg_sessions() as session:
        new_order = OrderService.create_order(session, data["customer"], order_data(data, carpet_id))
        new_order_id = new_order.id
    path = f"/api/carpets/{carpet_id}/passport"
    customer = headers(data["customer"], "customer")
    first = checked(client.get(path + "?limit=1", headers=customer))
    second = checked(client.get(path + "?limit=1&offset=1", headers=customer))
    assert first["history"][0]["order_id"] == new_order_id
    assert second["history"][0]["order_id"] == data["order"]
    assert first["has_more"] is True and second["has_more"] is False
    assert client.get(path + "?limit=101", headers=customer).status_code == 422


def test_archive_reactivate_and_new_order_guard(facility, pg_sessions, pg_client):
    data, client = facility, pg_client
    carpet_id = carpet_data(pg_sessions, data)
    customer = headers(data["customer"], "customer")
    path = f"/api/carpets/{carpet_id}/active"
    assert client.patch(path, headers=customer, json={"is_active": False, "customer_id": 999}).status_code == 422
    assert client.patch(path, headers=customer, json={"is_active": "false"}).status_code == 422
    for _ in range(2):
        assert checked(client.patch(path, headers=customer, json={"is_active": False}))["is_active"] is False
    listed = checked(client.get(f"/api/carpets/customer/{data['customer']}", headers=customer))
    assert carpet_id not in [row["id"] for row in listed]
    archived = checked(client.get(f"/api/carpets/customer/{data['customer']}?include_inactive=true", headers=customer))
    assert carpet_id in [row["id"] for row in archived]
    assert client.get(f"/api/carpets/{carpet_id}/passport", headers=customer).status_code == 200
    assert client.post("/api/orders/", headers=customer, json=order_data(data, carpet_id)).status_code == 422
    assert checked(client.patch(path, headers=customer, json={"is_active": True}))["is_active"] is True
    assert client.post("/api/orders/", headers=customer, json=order_data(data, carpet_id)).status_code == 201


def test_archive_and_checkout_are_serialized(facility, pg_sessions, pg_client):
    data = facility
    carpet_id = carpet_data(pg_sessions, data)
    result = race(pg_sessions, [
        lambda session: CarpetService.set_active(session, carpet_id, data["customer"], False),
        lambda session: OrderService.create_order(session, data["customer"], order_data(data, carpet_id)),
    ])
    assert result in [["ok", "ok"], ["conflict", "ok"]]
    with pg_sessions() as session:
        assert session.get(Carpet, carpet_id).is_active is False
        items = session.scalars(select(OrderItem).where(OrderItem.carpet_id == carpet_id)).all()
        assert len(items) == (2 if result == ["ok", "ok"] else 1)


def test_checkout_refreshes_a_previously_loaded_carpet_after_archiving(facility, pg_sessions, pg_client):
    data = facility
    carpet_id = carpet_data(pg_sessions, data)
    with pg_sessions() as checkout:
        old = checkout.get(Carpet, carpet_id)
        assert old.is_active is True
        with pg_sessions() as archive:
            CarpetService.set_active(archive, carpet_id, data["customer"], False)
        with pytest.raises(ValueError, match="halı bulunamadı"):
            OrderService.create_order(checkout, data["customer"], order_data(data, carpet_id))
        checkout.rollback()


@pytest.mark.parametrize("model", [Carpet, Order, OrderItem, CarpetInspection, Quote, QuoteItem,
                                 QuoteDecision, Appointment, TransportTask, TransportTaskStatusHistory])
def test_tracking_models_use_gamze_sql_names_and_types(pg_sessions, model):
    engine = pg_sessions.kw["bind"]
    sql_columns = {row["name"]: row for row in inspect_database(engine).get_columns(model.__tablename__)}
    for column in model.__table__.columns:
        assert column.name in sql_columns
        assert column.type.compile(dialect=engine.dialect) == sql_columns[column.name]["type"].compile(dialect=engine.dialect)
