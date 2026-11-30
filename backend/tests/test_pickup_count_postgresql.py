from app.models.appointment import Appointment
from app.models.carpet import Carpet
from app.models.order import Order
from app.models.order_item import OrderItem
from app.models.transport_task import PickupItemCount, TransportTask
from app.services.transport_task_service import TransportTaskService
from test_appointments_postgresql import pg_client  # noqa: F401
from test_facility_quotes_postgresql import checked
from test_transport_postgresql import pg_logistics, pg_sessions, task_data  # noqa: F401
from test_transport_tasks import headers


def test_pickup_checks_and_records_courier_count(pg_client, pg_logistics, pg_sessions):
    logistics = pg_logistics
    courier = headers(logistics["courier"], "courier")
    appointment_id = logistics["appointments"][0]
    with pg_sessions() as session:
        appointment = session.get(Appointment, appointment_id)
        order_id = appointment.order_id
        customer_id = appointment.requested_by
        for name in ("Salon", "Koridor"):
            carpet = Carpet(customer_id=customer_id, name=name)
            session.add(carpet)
            session.flush()
            session.add(OrderItem(order_id=order_id, carpet_id=carpet.id, customer_id=customer_id, declared_name=name))
        session.commit()
        task_id = TransportTaskService.create_task(session, logistics["owner"], task_data(logistics)).id
        TransportTaskService.update_status(session, logistics["courier"], task_id, "in_progress")

    url = f"/api/transport-tasks/{task_id}"
    context = checked(pg_client.get(url + "/context", headers=courier))
    assert context["order_item_count"] == 2 and context["pickup_count"] is None
    endpoint = url + "/complete-pickup"
    assert pg_client.post(endpoint, headers=headers(customer_id, "customer"), json={"picked_up_count": 2}).status_code == 403
    assert pg_client.post(endpoint, headers=courier, json={"picked_up_count": "2"}).status_code == 422
    for count in (0, 1, 3):
        result = pg_client.post(endpoint, headers=courier, json={"picked_up_count": count})
        assert result.status_code == 409 and "Beklenen adet: 2" in result.json()["detail"]
    with pg_sessions() as session:
        assert session.get(PickupItemCount, task_id) is None
        assert session.get(TransportTask, task_id).status == "in_progress"
        assert session.get(Order, order_id).status == "pickup_scheduled"
        assert session.get(Appointment, appointment_id).status == "confirmed"

    body = {"picked_up_count": 2}
    completed = checked(pg_client.post(endpoint, headers=courier, json=body))
    assert completed["status"] == "completed"
    verification = completed["pickup_count"]
    assert verification["picked_up_count"] == 2 and verification["recorded_by"] == logistics["courier"]
    assert checked(pg_client.post(endpoint, headers=courier, json=body)) == completed
    assert pg_client.post(endpoint, headers=courier, json={"picked_up_count": 1}).status_code == 409
    last_context = checked(pg_client.get(url + "/context", headers=courier))
    assert last_context["pickup_count"] == verification
    with pg_sessions() as session:
        assert session.get(Order, order_id).status == "picked_up"
        assert session.get(Appointment, appointment_id).status == "completed"
