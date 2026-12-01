"""Firma panelinin tesis → kontrol → teklif → müşteri kararı HTTP akışı."""
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy import insert, select

from app.models.carpet import Carpet
from app.models.carpet_type import CarpetType
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.vendor import Vendor
from app.models.vendor_staff import VendorStaff, VendorStaffRole
from app.models.vendor_stain_price import VendorStainPrice
from app.services.quote_service import QuoteService
from test_appointments_postgresql import pg_booking, pg_client, race  # noqa: F401
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401
from test_transport_tasks import headers


@pytest.fixture()
def facility(pg_booking, pg_sessions):
    data = dict(pg_booking)
    with pg_sessions() as session:
        order = session.get(Order, data['orders'][0])
        order.status = 'picked_up'
        carpet_type = session.scalar(select(CarpetType).where(CarpetType.is_active.is_(True)))
        data['type'] = carpet_type.id
        items = []
        for name in ['Salon', 'Koridor']:
            # This fixture also runs before SQL 76 in the schema upgrade test.
            carpet_id = session.scalar(insert(Carpet.__table__).values(
                customer_id=data['customer'], name=name, carpet_type_id=carpet_type.id,
                length_m=Decimal('2'), width_m=Decimal('3'),
            ).returning(Carpet.id))
            item = OrderItem(order_id=order.id, customer_id=data['customer'], carpet_id=carpet_id,
                             declared_name=name, declared_carpet_type_id=carpet_type.id,
                             declared_length_m=Decimal('2'), declared_width_m=Decimal('3'))
            session.add(item)
            session.flush()
            items.append(item.id)
        session.commit()
        data.update(order=order.id, items=items)
    return data


def checked(response, status=200):
    assert response.status_code == status, response.text
    return response.json()


def inspect(client, data):
    owner = headers(data['owner'], 'vendor_owner')
    path = f"/api/orders/{data['order']}/status?new_status="
    checked(client.patch(path + 'at_facility', headers=owner))
    checked(client.patch(path + 'under_inspection', headers=owner))
    inspections = []
    for item in data['items']:
        inspections.append(checked(client.post(f'/api/inspections/order-item/{item}', headers=owner, json={
            'carpet_type_id': data['type'], 'length_m': '2.100', 'width_m': '3.000',
            'has_stains': True, 'condition_description': 'Saçak aşınması', 'inspection_note': 'Tesiste ölçüldü',
        }), 201))
    return inspections


def draft(client, data, **extra):
    return checked(client.post('/api/quotes/', headers=headers(data['owner'], 'vendor_owner'), json={
        'order_id': data['order'], 'quote_type': 'final', **extra,
    }), 201)


def line(client, data, quote, inspection, **extra):
    return client.post(f"/api/quotes/{quote['id']}/items", headers=headers(data['owner'], 'vendor_owner'), json={
        'line_type': 'washing', 'description': 'Kontrollü yıkama', 'pricing_unit': 'per_sqm',
        'quantity': inspection['sqm'], 'unit_price': '35.50',
        'order_item_id': inspection['order_item_id'], 'inspection_id': inspection['id'], **extra,
    })


def send(client, data, quote):
    return client.patch(f"/api/quotes/{quote['id']}/send", headers=headers(data['owner'], 'vendor_owner'), json={})


def test_stain_quote_items_use_facility_observations_and_active_tariff_snapshots(facility, pg_client, pg_sessions):
    data, client = facility, pg_client
    inspections = inspect(client, data)
    inspection = inspections[0]
    quote = draft(client, data)
    for entry in inspections:
        quote = checked(line(client, data, quote, entry), 201)
    owner = headers(data["owner"], "vendor_owner")
    evidence_path = f"/api/evidence/order-item/{inspection['order_item_id']}/stains"

    def record(stain_type_id, quantity, **extra):
        return checked(client.post(evidence_path, headers=owner, json={
            "inspection_id": inspection["id"], "stain_type_id": stain_type_id, "quantity": quantity, **extra,
        }), 201)

    replaced = record(1, 20)
    record(1, 2, supersedes_id=replaced["id"])
    record(1, 1)
    for stain_type_id in (2, 3, 4):
        record(stain_type_id, 5)

    def add_tariff(session, stain_type_id, unit, amount):
        session.add(VendorStainPrice(vendor_id=data["vendor"], stain_type_id=stain_type_id,
                                    pricing_unit=unit, unit_price=Decimal(amount)))

    with pg_sessions() as session:
        add_tariff(session, 1, "per_stain", "10.50")
        add_tariff(session, 2, "per_sqm", "5.25")
        add_tariff(session, 3, "per_carpet", "7.25")
        session.commit()

    url = f"/api/quotes/{quote['id']}/stain-treatment-items"
    body = {"inspection_id": inspection["id"]}
    assert client.post(url, headers=headers(data["customer"], "customer"), json=body).status_code == 403
    assert client.post(url, headers=owner, json={**body, "unit_price": 0}).status_code == 422
    assert client.post(url, headers=owner, json=body).status_code == 409
    assert checked(client.get(f"/api/quotes/order/{data['order']}", headers=owner))[0]["items"] == quote["items"]

    with pg_sessions() as session:
        add_tariff(session, 4, "fixed", "9")
        session.commit()
    result = checked(client.post(url, headers=owner, json=body), 201)
    stains = [item for item in result["items"] if item["line_type"] == "stain_treatment"]
    assert [(item["pricing_unit"], item["quantity"], item["line_total"]) for item in stains] == [
        ("per_stain", 3, 31.50), ("per_sqm", 6.3, 33.08), ("per_carpet", 1, 7.25), ("fixed", 1, 9),
    ]
    assert {item["inspection_id"] for item in stains} == {inspection["id"]}
    assert client.post(url, headers=owner, json=body).status_code == 409

    with pg_sessions() as session:
        tariff = session.scalar(select(VendorStainPrice).where(
            VendorStainPrice.vendor_id == data["vendor"], VendorStainPrice.stain_type_id == 1,
        ))
        tariff.unit_price = Decimal("100")
        session.commit()
    assert checked(send(client, data, quote))["items"] == result["items"]
    assert client.post(url, headers=owner, json=body).status_code == 409


@pytest.mark.parametrize('decision,expected', [('accepted', 'awaiting_payment'), ('rejected', 'price_rejected')])
def test_two_carpet_quote_decision_preserves_snapshots_and_blocks_washing(facility, pg_client, decision, expected):
    data, client = facility, pg_client
    inspections = inspect(client, data)
    quote = draft(client, data)
    for inspection in inspections:
        quote = checked(line(client, data, quote, inspection), 201)
    assert quote['total_amount'] == 447.30
    assert quote['items'][0]['length_m'] == 2.1
    assert quote['items'][0]['width_m'] == 3
    checked(send(client, data, quote))
    customer = headers(data['customer'], 'customer')
    path = f"/api/quotes/{quote['id']}/decision"
    result = checked(client.post(path, headers=customer, json={'decision': decision, 'reason': 'Müşteri kararı'}))
    assert result['decision']['total_amount'] == 447.30
    assert result['decision']['reason'] == 'Müşteri kararı'
    assert checked(client.get(f"/api/orders/{data['order']}", headers=customer))['status'] == expected
    assert client.post(path, headers=customer, json={'decision': decision}).status_code == 409
    assert client.delete(f"/api/quotes/{quote['id']}/items/{quote['items'][0]['id']}", headers=headers(data['owner'], 'vendor_owner')).status_code == 409
    assert client.patch(f"/api/orders/{data['order']}/status?new_status=washing", headers=headers(data['owner'], 'vendor_owner')).status_code == 422
    assert checked(client.get(f"/api/quotes/order/{data['order']}", headers=customer))[0]['decision'] == result['decision']


def test_incomplete_or_stale_quote_can_be_fixed_in_same_draft(facility, pg_client):
    data, client = facility, pg_client
    owner = headers(data['owner'], 'vendor_owner')
    inspections = inspect(client, data)
    quote = draft(client, data)
    assert client.post('/api/quotes/', headers=owner, json={'order_id': data['order'], 'quote_type': 'final'}).status_code == 409
    assert line(client, data, quote, inspections[0], quantity=1).status_code == 409
    quote = checked(line(client, data, quote, inspections[0]), 201)
    assert send(client, data, quote).status_code == 409
    quote = checked(line(client, data, quote, inspections[1]), 201)
    new_inspection = checked(client.post(f"/api/inspections/order-item/{data['items'][0]}", headers=owner, json={
        'carpet_type_id': data['type'], 'length_m': 2, 'width_m': 3, 'has_stains': False,
    }), 201)
    assert new_inspection['version_number'] == 2
    assert send(client, data, quote).status_code == 409
    mixed = line(client, data, quote, new_inspection, line_type='stain_treatment')
    assert mixed.status_code == 409
    assert 'eski kontrol sürümüne' in mixed.json()['detail']
    item_path = f"/api/quotes/{quote['id']}/items/{quote['items'][0]['id']}"
    assert client.delete(item_path, headers=headers(data['courier'], 'vendor_owner')).status_code == 403
    checked(client.delete(item_path, headers=owner))
    assert client.delete(item_path, headers=owner).status_code == 404
    quote = checked(line(client, data, quote, new_inspection), 201)
    checked(send(client, data, quote))
    assert checked(client.get(f"/api/orders/{data['order']}", headers=headers(data['customer'], 'customer')))['status'] == 'awaiting_price_approval'
    assert len(checked(client.get(f"/api/inspections/order-item/{data['items'][0]}", headers=owner))) == 2


def test_revision_preserves_rejected_quote_and_only_latest_sent_version_can_be_accepted(facility, pg_client):
    data, client = facility, pg_client
    inspections = inspect(client, data)
    original = draft(client, data)
    for inspection in inspections:
        checked(line(client, data, original, inspection), 201)
    checked(send(client, data, original))
    customer = headers(data['customer'], 'customer')
    first = checked(client.post(f"/api/quotes/{original['id']}/decision", headers=customer, json={'decision': 'rejected', 'reason': 'Fiyat yüksek'}))
    revised = draft(client, data, previous_quote_id=original['id'], revision_reason='İndirim uygulandı')
    for inspection in inspections:
        checked(line(client, data, revised, inspection, unit_price='30'), 201)
    checked(send(client, data, revised))
    newest = draft(client, data, previous_quote_id=revised['id'], revision_reason='İkinci fiyat düzeltmesi')
    for inspection in inspections:
        checked(line(client, data, newest, inspection, unit_price='25'), 201)
    checked(send(client, data, newest))
    assert client.post(f"/api/quotes/{revised['id']}/decision", headers=customer, json={'decision': 'accepted'}).status_code == 409
    checked(client.post(f"/api/quotes/{newest['id']}/decision", headers=customer, json={'decision': 'accepted'}))
    history = checked(client.get(f"/api/quotes/order/{data['order']}", headers=customer))
    assert [row['version_number'] for row in history] == [3, 2, 1]
    assert history[-1]['decision'] == first['decision']
    assert history[0]['decision']['total_amount'] == 315


@pytest.mark.parametrize('role', ['quality_control', 'operations_staff'])
def test_operations_and_quality_control_can_inspect_but_cannot_quote(facility, pg_client, pg_sessions, role):
    data, client = facility, pg_client
    with pg_sessions() as session:
        staff = session.get(VendorStaff, data['staff'])
        session.add(VendorStaffRole(staff_id=staff.id, role_code=role, assigned_by=data['owner']))
        session.commit()
    qc = headers(data['courier'], role)
    owner = headers(data['owner'], 'vendor_owner')
    if role == 'quality_control':
        assert client.patch(f"/api/orders/{data['order']}/status?new_status=at_facility", headers=qc).status_code == 403
    checked(client.patch(f"/api/orders/{data['order']}/status?new_status=at_facility", headers=owner if role == 'quality_control' else qc))
    checked(client.patch(f"/api/orders/{data['order']}/status?new_status=under_inspection", headers=qc))
    path = f"/api/inspections/order-item/{data['items'][0]}"
    checked(client.post(path, headers=qc, json={'carpet_type_id': data['type'], 'length_m': 2, 'width_m': 3, 'has_stains': False}), 201)
    assert len(checked(client.get(path, headers=qc))) == 1
    assert client.post('/api/quotes/', headers=qc, json={'order_id': data['order'], 'quote_type': 'final'}).status_code == 403
    assert client.get(path, headers=headers(data['customer'], 'vendor_owner')).status_code == 404


def test_parallel_draft_creation_resumes_one_persisted_quote(facility, pg_sessions, pg_client):
    data = facility
    inspect(pg_client, data)
    create = lambda session: QuoteService.create_quote(session, data['owner'], {'order_id': data['order'], 'quote_type': 'final'})
    assert race(pg_sessions, [create, create]) == ['conflict', 'ok']
    quotes = checked(pg_client.get(f"/api/quotes/order/{data['order']}", headers=headers(data['owner'], 'vendor_owner')))
    assert len(quotes) == 1
    assert quotes[0]['status'] == 'draft'


def test_sending_and_removing_a_line_cannot_publish_an_incomplete_quote(facility, pg_sessions, pg_client):
    data, client = facility, pg_client
    inspections = inspect(client, data)
    quote = draft(client, data)
    for inspection in inspections:
        quote = checked(line(client, data, quote, inspection), 201)
    result = race(pg_sessions, [
        lambda session: QuoteService.send_quote(session, data['owner'], quote['id'], None),
        lambda session: QuoteService.remove_item(session, data['owner'], quote['id'], quote['items'][0]['id']),
    ])
    assert result == ['conflict', 'ok']
    saved = checked(client.get(f"/api/quotes/order/{data['order']}", headers=headers(data['owner'], 'vendor_owner')))[0]
    assert (saved['status'], len(saved['items'])) in [('draft', 1), ('sent', 2)]


def test_facility_reads_an_individual_order_with_vendor_scope(facility, pg_sessions, pg_client):
    data = facility
    base = f"/api/orders/vendor/{data['vendor']}"
    path = f"{base}/{data['order']}"
    owner = headers(data["owner"], "vendor_owner")
    customer = headers(data["customer"], "customer")
    with pg_sessions.begin() as db:
        outside_vendor = Vendor(
            owner_user_id=data["customer"], company_name="Diğer firma", phone_number="5550000000",
            status="approved", reviewed_by=data["owner"], reviewed_at=datetime.now(timezone.utc),
        )
        db.add(outside_vendor)
        db.flush()
        other_order = Order(vendor_id=outside_vendor.id, customer_id=data["customer"])
        db.add(other_order)
        db.add(VendorStaffRole(staff_id=data["staff"], role_code="quality_control", assigned_by=data["owner"]))
        db.flush()
        other_order_id, outside_vendor_id = other_order.id, outside_vendor.id

    response = pg_client.get(path, headers=owner)
    order = checked(response)
    assert response.headers["cache-control"] == "private, no-store"
    assert order["vendor_id"] == data["vendor"] and order["status"] == "picked_up"
    assert {item["id"] for item in order["items"]} == set(data["items"])
    assert order == checked(pg_client.get(f"/api/orders/{data['order']}", headers=customer))
    quality = headers(data["courier"], "quality_control")
    assert checked(pg_client.get(path, headers=quality)) == order
    assert pg_client.get(path).status_code == 401
    assert pg_client.get(path, headers=customer).status_code == 403
    assert pg_client.get(path, headers=headers(data["customer"], "vendor_owner")).status_code == 404
    assert pg_client.get(f"{base}/{other_order_id}", headers=owner).status_code == 404
    assert pg_client.get(f"/api/orders/vendor/{outside_vendor_id}/{other_order_id}", headers=owner).status_code == 404
    assert pg_client.get(f"{base}/0", headers=owner).status_code == 422
    assert "items" in checked(pg_client.get(f"{base}/operations", headers=owner))
