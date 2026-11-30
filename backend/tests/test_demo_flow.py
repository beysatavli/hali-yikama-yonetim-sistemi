import pytest
from sqlalchemy import select

from app.models.order import Order
from app.models.appointment import Appointment
from app.models.transport_task import TransportTask
from app.scripts import seed_demo
from test_security_integration import env  # noqa: F401
from test_transport_tasks import headers, logistics  # noqa: F401


def task(client):
    response = client.post('/api/transport-tasks/', headers=headers(1, 'vendor_owner'), json={
        'appointment_id': 1, 'staff_id': 101, 'vehicle_id': 1,
    })
    assert response.status_code == 201, response.text
    return response.json()['id']


def test_driver_context_and_atomic_pickup_updates_customer_order(logistics):
    client, sessions = logistics
    task_id = task(client)
    courier = headers(3, 'courier')
    context = client.get(f'/api/transport-tasks/{task_id}/context', headers=courier)
    assert context.status_code == 200
    assert context.json()['order_id'] == 1
    assert context.json()['address']['recipient_name'] == 'Müşteri'
    assert client.get(f'/api/transport-tasks/{task_id}/context', headers=headers(5, 'courier')).status_code == 404
    assert client.get(f'/api/transport-tasks/{task_id}/context', headers=headers(7, 'customer')).status_code == 403
    assert client.post(f'/api/transport-tasks/{task_id}/complete-pickup', headers=courier).status_code == 409
    with sessions() as session:
        assert session.get(Order, 1).status == 'pickup_scheduled'
        assert session.get(TransportTask, task_id).status == 'assigned'
    assert client.patch(f'/api/transport-tasks/{task_id}/status', headers=courier, json={'status': 'in_progress'}).status_code == 200
    response = client.post(f'/api/transport-tasks/{task_id}/complete-pickup', headers=courier)
    assert response.status_code == 200, response.text
    with sessions() as session:
        assert session.get(Order, 1).status == 'picked_up'
        assert session.get(TransportTask, task_id).status == 'completed'
        assert session.get(Appointment, 1).status == 'completed'
    assert client.post(f'/api/transport-tasks/{task_id}/complete-pickup', headers=courier).status_code == 409


def test_pickup_completion_does_not_rewrite_wrong_order_stage(logistics):
    client, sessions = logistics
    task_id = task(client)
    courier = headers(3, 'courier')
    assert client.patch(f'/api/transport-tasks/{task_id}/status', headers=courier, json={'status': 'in_progress'}).status_code == 200
    with sessions() as session:
        session.get(Order, 1).status = 'cancelled'
        session.commit()
    assert client.post(f'/api/transport-tasks/{task_id}/complete-pickup', headers=courier).status_code == 409
    with sessions() as session:
        assert session.get(Order, 1).status == 'cancelled'
        assert session.get(TransportTask, task_id).status == 'in_progress'


@pytest.mark.parametrize('url,mode', [
    ('postgresql+psycopg://localhost:55440/production', '1'),
    ('postgresql+psycopg://db.example.com:55440/hali_yikama_demo', '1'),
    ('postgresql+psycopg://localhost:5432/hali_yikama_demo', '1'),
    ('postgresql+psycopg://localhost:55440/hali_yikama_demo?host=db.example.com', '1'),
    ('postgresql+psycopg://localhost:55440/hali_yikama_demo', '0'),
])
def test_demo_seed_refuses_other_databases(monkeypatch, url, mode):
    monkeypatch.setattr(seed_demo, 'DATABASE_URL', url)
    monkeypatch.setenv('DEMO_MODE', mode)
    with pytest.raises(RuntimeError):
        seed_demo.require_demo_database()


def test_demo_seed_accepts_only_explicit_local_demo(monkeypatch):
    monkeypatch.setattr(seed_demo, 'DATABASE_URL', 'postgresql+psycopg://demo_user@127.0.0.1:55440/hali_yikama_demo')
    monkeypatch.setenv('DEMO_MODE', '1')
    seed_demo.require_demo_database()
