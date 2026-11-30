import { useCallback, useState } from 'react'
import { api } from './pricingApi'
import { ActionFeedback, LoadFeedback } from './OperationsFeedback'
import {
  appointmentTypeLabels, loadAppointments, orderLabel, readPages, slotLabel, tasksPath, taskStatusLabels,
  useOperation, useOperationsData, vehiclesPath,
  type Appointment, type AssignmentOptions, type DispatchOrder, type TimeSlot, type TransportTask, type Vehicle,
} from './operationsApi'

type Assignment = { appointment_id: number; staff_id: number; vehicle_id: number; notes: string | null }

function canAssign(appointment: Appointment, order: DispatchOrder | undefined, tasks: TransportTask[]) {
  if (appointment.status !== 'confirmed' || !order ||
      tasks.some((task) => task.appointment_id === appointment.id && task.status !== 'cancelled')) return false
  const stages = { pickup: ['pickup_scheduled'], delivery: ['ready_for_delivery', 'out_for_delivery'],
    return: ['price_rejected', 'return_scheduled', 'returning'] }
  return stages[appointment.appointment_type].includes(order.status)
}

function AssignmentForm({ eligible, options, orders, slots, busy, onSubmit, onClose }: {
  eligible: Appointment[]; options: AssignmentOptions; orders: DispatchOrder[]; slots: TimeSlot[]; busy: boolean
  onSubmit: (assignment: Assignment) => void; onClose: () => void
}) {
  const [appointment, setAppointment] = useState('')
  const [staff, setStaff] = useState('')
  const [vehicle, setVehicle] = useState('')
  const [notes, setNotes] = useState('')
  const enabled = eligible.some((item) => String(item.id) === appointment) &&
    options.staff.some((item) => String(item.staff_id) === staff) &&
    options.vehicles.some((item) => String(item.vehicle_id) === vehicle)

  return <form className="operation-form" aria-label="Kurye ve araç ataması" onSubmit={(event) => {
    event.preventDefault()
    if (enabled && !busy) onSubmit({ appointment_id: Number(appointment), staff_id: Number(staff),
      vehicle_id: Number(vehicle), notes: notes.trim() || null })
  }}>
    <h3>Görev Ata</h3>
    <label>Onaylı randevu<select required value={appointment} onChange={(e) => setAppointment(e.target.value)}>
      <option value="">Randevu seçin</option>
      {eligible.map((item) => {
        const order = orders.find((row) => row.id === item.order_id)
        const slot = slots.find((row) => row.id === item.time_slot_id)
        return <option key={item.id} value={item.id}>
          {orderLabel(order, item.order_id)} · {appointmentTypeLabels[item.appointment_type]}{slot ? ' · ' + slotLabel(slot) : ''}
        </option>
      })}
    </select></label>
    <label>Kurye<select required value={staff} onChange={(e) => setStaff(e.target.value)}>
      <option value="">Kurye seçin</option>
      {options.staff.map((item) => <option key={item.staff_id} value={item.staff_id}>{item.full_name}</option>)}
    </select></label>
    <label>Araç<select required value={vehicle} onChange={(e) => setVehicle(e.target.value)}>
      <option value="">Araç seçin</option>
      {options.vehicles.map((item) => <option key={item.vehicle_id} value={item.vehicle_id}>{item.license_plate}</option>)}
    </select></label>
    <label>Not<textarea maxLength={2000} value={notes} onChange={(e) => setNotes(e.target.value)} /></label>
    <div className="operation-actions">
      <button type="submit" disabled={busy || !enabled}>Atamayı Kaydet</button>
      <button type="button" disabled={busy} onClick={onClose}>Vazgeç</button>
    </div>
  </form>
}

export default function FirmaTasimaGorevleri({ token, vendorId }: { token: string; vendorId: number }) {
  const [form, setForm] = useState(false)
  const [cancel, setCancel] = useState<number | null>(null)
  const [filter, setFilter] = useState('')
  const load = useCallback(() => Promise.all([
    loadAppointments(vendorId, token),
    readPages<TransportTask>(tasksPath(vendorId), token),
    api<AssignmentOptions>(tasksPath(vendorId) + '/assignment-options', token),
    readPages<Vehicle>(vehiclesPath(vendorId) + '?include_archived=true', token),
  ]).then(([schedule, tasks, options, vehicles]) => ({ ...schedule, tasks, options, vehicles })), [vendorId, token])
  const result = useOperationsData(load)
  const operation = useOperation(result.reload)
  const data = result.data
  const eligible = data?.appointments.filter((item) => canAssign(item, data.orders.find((order) => order.id === item.order_id), data.tasks)) ?? []
  const needsPickupPlan = data?.appointments.some((item) => item.appointment_type === 'pickup' && item.status === 'confirmed' &&
    data.orders.some((order) => order.id === item.order_id && order.status === 'pending'))
  const shown = data?.tasks.filter((task) => !filter || task.status === filter)

  return <>
    <div className="operation-tools">
      <label>Görev durumu<select value={filter} onChange={(e) => { setFilter(e.target.value); setCancel(null); operation.reset() }}>
        <option value="">Tümü</option>
        {Object.entries(taskStatusLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </select></label>
      <button disabled={operation.busy || !data || eligible.length === 0 || form ||
          data.options.staff.length === 0 || data.options.vehicles.length === 0}
        onClick={() => { setForm(true); setCancel(null); operation.reset() }}>Görev Ata</button>
      <button disabled={operation.busy || result.loading} onClick={result.reload}>Yenile</button>
    </div>
    {data && eligible.length === 0 && <p>Atamaya hazır randevu bulunamadı.</p>}
    {needsPickupPlan && <p>Onaylanan alım için Randevular ekranında <strong>Alımı Planla</strong> işlemini kullanın.</p>}
    {data && data.options.staff.length === 0 && <p>Aktif kurye bulunamadı.</p>}
    {data && data.options.vehicles.length === 0 && <p>Aktif araç bulunamadı.</p>}
    {data && form && <AssignmentForm eligible={eligible} orders={data.orders} options={data.options} slots={data.slots} busy={operation.busy}
      onClose={() => { setForm(false); operation.reset() }}
      onSubmit={(body) => void operation.run(() => api('/api/transport-tasks/', token, 'POST', body),
        'Kurye ve araç atandı.', () => setForm(false))} />}
    <ActionFeedback {...operation} />
    <LoadFeedback {...result} />
    {data && shown && (shown.length === 0 ? <p>Taşıma görevi bulunamadı.</p> : <div className="operation-table"><table>
      <thead><tr>{['Görev', 'Sipariş', 'Randevu', 'Kurye', 'Araç', 'Durum', 'İşlem'].map((label) => <th key={label} scope="col">{label}</th>)}</tr></thead>
      <tbody>{shown.map((task) => {
        const appointment = data.appointments.find((item) => item.id === task.appointment_id)
        const order = data.orders.find((item) => item.id === appointment?.order_id)
        const slot = data.slots.find((item) => item.id === appointment?.time_slot_id)
        const staff = data.options.staff.find((item) => item.staff_id === task.staff_id)
        const vehicle = data.vehicles.find((item) => item.id === task.vehicle_id)
        return <tr key={task.id}>
          <th scope="row">#{task.id}</th>
          <td>{appointment ? orderLabel(order, appointment.order_id) : '—'}</td>
          <td>{appointment ? appointmentTypeLabels[appointment.appointment_type] : 'Randevu #' + task.appointment_id}
            {slot && <p>{slotLabel(slot)}</p>}{task.notes && <p>{task.notes}</p>}</td>
          <td>{staff?.full_name ?? 'Kurye #' + task.staff_id}</td>
          <td>{vehicle?.license_plate ?? 'Araç #' + task.vehicle_id}</td><td>{taskStatusLabels[task.status]}</td>
          <td>{['assigned', 'in_progress'].includes(task.status) && <div className="operation-actions">
            {cancel === task.id ? <>
              <button disabled={operation.busy} onClick={() => void operation.run(() => api(
                '/api/transport-tasks/' + task.id + '/status', token, 'PATCH', { status: 'cancelled' },
              ), 'Görev iptal edildi.', () => setCancel(null))}>İptali Onayla</button>
              <button disabled={operation.busy} onClick={() => { setCancel(null); operation.reset() }}>Vazgeç</button>
            </> : <button disabled={operation.busy} onClick={() => {
              operation.reset(); setForm(false); setCancel(task.id)
            }}>Görevi İptal Et</button>}
          </div>}</td>
        </tr>
      })}</tbody>
    </table></div>)}
  </>
}
