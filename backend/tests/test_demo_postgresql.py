from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from sqlalchemy import text

from app.models.order import Order
from app.models.appointment import Appointment
from app.models.transport_task import TransportTask
from app.services.transport_task_service import TransportTaskService
from test_transport_postgresql import pg_logistics, pg_sessions  # noqa: F401


def test_real_sql_pickup_completion_is_atomic_and_concurrent_safe(pg_sessions, pg_logistics):
    data = pg_logistics
    with pg_sessions() as session:
        task = TransportTaskService.create_task(session, data['owner'], {
            'appointment_id': data['appointments'][0], 'staff_id': data['staff'], 'vehicle_id': data['vehicle'],
        })
        task_id = task.id
        TransportTaskService.update_status(session, data['courier'], task_id, 'in_progress')
    barrier = Barrier(2)
    def complete():
        with pg_sessions() as session:
            session.execute(text("SET LOCAL lock_timeout = '5s'"))
            barrier.wait(timeout=10)
            try:
                TransportTaskService.complete_pickup(session, data['courier'], task_id)
                return 'completed'
            except ValueError:
                session.rollback()
                return 'conflict'
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(complete), pool.submit(complete)]
        assert sorted(f.result(timeout=20) for f in futures) == ['completed', 'conflict']
    with pg_sessions() as session:
        context = TransportTaskService.task_context(session, data['courier'], task_id)
        assert session.get(TransportTask, task_id).status == 'completed'
        assert session.get(Order, context['order_id']).status == 'picked_up'
        assert session.get(Appointment, data['appointments'][0]).status == 'completed'
        assert [row.new_status for row in TransportTaskService.task_history(session, data['courier'], task_id)] == [
            'assigned', 'in_progress', 'completed',
        ]
