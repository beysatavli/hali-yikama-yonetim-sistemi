"""Panelin kullandığı sipariş sözleşmesini izole veritabanında doğrula."""
from test_security_integration import env, make_carpet, make_customer, make_vendor  # noqa: F401


def new_order(client):
    owner, vendor_id = make_vendor(client, '5551000001')
    customer = make_customer(client, '5551000002')
    carpet_id = make_carpet(client, customer)
    address = {
        'recipient_name': 'Demo Müşteri', 'recipient_phone': '5551000002',
        'city_name': 'İstanbul', 'district_name': 'Kadıköy',
        'neighborhood': 'Moda', 'address_line': 'Demo Sokak No: 1',
    }
    created = client.post('/api/orders/', headers=customer, json={
        'vendor_id': vendor_id, 'pickup_address': address,
        'delivery_address': address, 'items': [{'carpet_id': carpet_id}],
    })
    assert created.status_code == 201, created.text
    return owner, vendor_id, created.json()['id']


def test_panel_query_contract_and_persistence(env):
    client, _ = env
    owner, vendor_id, order_id = new_order(client)
    wrong_request = client.patch(f'/api/orders/{order_id}/status', headers=owner,
                                 json={'status': 'Randevu Onaylandı'})
    assert wrong_request.status_code == 422
    changed = client.patch(f'/api/orders/{order_id}/status', headers=owner,
                           params={'new_status': 'pickup_scheduled'})
    assert changed.status_code == 200, changed.text
    reloaded = client.get(f'/api/orders/vendor/{vendor_id}', headers=owner)
    assert reloaded.status_code == 200
    assert reloaded.json()[0]['status'] == 'pickup_scheduled'
    assert reloaded.json()[0]['addresses'][0]['recipient_name'] == 'Demo Müşteri'


def test_invalid_or_foreign_update_preserves_order(env):
    client, _ = env
    owner, vendor_id, order_id = new_order(client)
    other, _ = make_vendor(client, '5551000003', 'Başka Firma')
    path = f'/api/orders/{order_id}/status'
    assert client.patch(path, headers=other, params={'new_status': 'pickup_scheduled'}).status_code == 403
    assert client.patch(path, headers=owner, params={'new_status': 'delivered'}).status_code == 422
    assert client.get(f'/api/orders/vendor/{vendor_id}', headers=owner).json()[0]['status'] == 'pending'
