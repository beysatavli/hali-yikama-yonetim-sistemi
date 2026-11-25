import { useCallback, useState } from 'react'
import { api } from './pricingApi'
import FirmaSaatAraliklari from './FirmaSaatAraliklari'
import { ActionFeedback, LoadFeedback } from './OperationsFeedback'
import {
  appointmentStatusLabels, appointmentTypeLabels, canPropose, loadAppointments, orderLabel,
  slotHasSpace, slotLabel, useOperation, useOperationsData,
  type Appointment, type AppointmentStatus, type AppointmentType, type DispatchOrder, type TimeSlot,
} from './operationsApi'

type Props = { token: string; vendorId: number; canPlanPickup: boolean }
type ProposalProps = {
  appointment?: Appointment; orders: DispatchOrder[]; appointments: Appointment[]; slots: TimeSlot[]
  busy: boolean; onClose: () => void; onSubmit: (data: Record<string, unknown>) => void
}

function AppointmentProposal({ appointment, orders, appointments, slots, busy, onSubmit, onClose }: ProposalProps) {
  const [type, setType] = useState<AppointmentType>(appointment?.appointment_type ?? 'pickup')
  const [order, setOrder] = useState('')
  const [slot, setSlot] = useState('')
  const [note, setNote] = useState(appointment?.notes ?? '')
  const eligible = orders.filter((item) => canPropose(item, type, appointments))
  const available = slots.filter((item) => item.slot_type === type && item.id !== appointment?.time_slot_id && slotHasSpace(item))
  const canSubmit = Boolean((appointment || eligible.some((item) => String(item.id) === order)) &&
    available.some((item) => String(item.id) === slot))

  return <form className="operation-form" aria-label={appointment ? 'Alternatif randevu' : 'Randevu önerisi'}
    onSubmit={(event) => {
      event.preventDefault()
      if (busy || !canSubmit) return
      onSubmit({
        ...(!appointment ? { order_id: Number(order), appointment_type: type } : {}),
        time_slot_id: Number(slot), notes: note.trim() || null,
      })
    }}>
    <h3>{appointment ? 'Alternatif Saat Öner' : 'Randevu Öner'}</h3>
    {appointment ? <p>Yeni teklif açıldığında önceki randevu ve başlamamış görevi iptal edilir.</p> : <>
      <label>Randevu türü<select value={type} onChange={(e) => {
        setType(e.target.value as AppointmentType); setOrder(''); setSlot('')
      }}>{Object.entries(appointmentTypeLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
      <label>Sipariş<select required value={order} onChange={(e) => setOrder(e.target.value)}>
        <option value="">Sipariş seçin</option>
        {eligible.map((item) => <option key={item.id} value={item.id}>{orderLabel(item, item.id)}</option>)}
      </select></label>
      {eligible.length === 0 && <p>Bu türde randevuya uygun sipariş bulunamadı.</p>}
    </>}
    <label>Saat aralığı<select required value={slot} onChange={(e) => setSlot(e.target.value)}>
      <option value="">Saat aralığı seçin</option>
      {available.map((item) => <option key={item.id} value={item.id}>{slotLabel(item)} · {item.remaining_capacity} yer</option>)}
    </select></label>
    {available.length === 0 && <p>Uygun saat aralığı bulunamadı. Saat Aralıkları sekmesinden yeni aralık açabilirsiniz.</p>}
    <label>Not<textarea maxLength={2000} value={note} onChange={(e) => setNote(e.target.value)} /></label>
    <div className="operation-actions">
      <button type="submit" disabled={busy || !canSubmit}>Öneriyi Gönder</button>
      <button type="button" disabled={busy} onClick={onClose}>Vazgeç</button>
    </div>
  </form>
}

function AppointmentRequests({ token, vendorId, canPlanPickup }: Props) {
  const [filter, setFilter] = useState<AppointmentStatus | ''>('')
  const [form, setForm] = useState<number | 'new' | null>(null)
  const [cancel, setCancel] = useState<number | null>(null)
  const load = useCallback(() => loadAppointments(vendorId, token), [vendorId, token])
  const result = useOperationsData(load)
  const operation = useOperation(result.reload)

  function closeForm() { setForm(null); operation.reset() }
  function changeStatus(item: Appointment, status: 'confirmed' | 'rejected' | 'cancelled') {
    return operation.run(() => api('/api/appointments/' + item.id + '/status', token, 'PATCH', { status }),
      'Randevu ' + appointmentStatusLabels[status].toLocaleLowerCase('tr-TR') + '.', () => setCancel(null))
  }

  const data = result.data
  const shown = data?.appointments.filter((item) => !filter || item.status === filter)
  const alternate = typeof form === 'number' ? data?.appointments.find((item) => item.id === form) : undefined

  return <>
    <div className="operation-tools">
      <label>Randevu durumu<select value={filter} onChange={(e) => {
        setFilter(e.target.value as AppointmentStatus | ''); closeForm(); setCancel(null)
      }}>
        <option value="">Tümü</option>
        {Object.entries(appointmentStatusLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </select></label>
      <button disabled={!data || operation.busy} onClick={() => { operation.reset(); setForm('new'); setCancel(null) }}>Randevu Öner</button>
      <button disabled={operation.busy || result.loading} onClick={result.reload}>Yenile</button>
    </div>
    {data && (form === 'new' || alternate) && <AppointmentProposal key={form} appointment={alternate}
      orders={data.orders} appointments={data.appointments} slots={data.slots} busy={operation.busy}
      onClose={closeForm} onSubmit={(body) => {
        const path = alternate ? '/api/appointments/' + alternate.id + '/reschedule' : '/api/appointments/'
        void operation.run(() => api(path, token, 'POST', body), 'Öneri müşterinin onayına gönderildi.', closeForm)
      }} />}
    <ActionFeedback {...operation} />
    <LoadFeedback {...result} />
    {data && shown && (shown.length === 0 ? <p>Randevu bulunamadı.</p> : <div className="operation-table"><table>
      <thead><tr>{['Sipariş', 'Tür', 'Saat aralığı', 'Öneren', 'Durum', 'İşlem'].map((text) => <th scope="col" key={text}>{text}</th>)}</tr></thead>
      <tbody>{shown.map((item) => {
        const order = data.orders.find((row) => row.id === item.order_id)
        const slot = data.slots.find((row) => row.id === item.time_slot_id)
        const editable = item.status === 'requested' || item.status === 'confirmed'
        const needsPickupPlan = item.appointment_type === 'pickup' && item.status === 'confirmed' && order?.status === 'pending'
        return <tr key={item.id}>
          <th scope="row">{orderLabel(order, item.order_id)}</th>
          <td>{appointmentTypeLabels[item.appointment_type]}</td>
          <td>{slot ? slotLabel(slot) : 'Saat #' + item.time_slot_id}{item.notes && <p>{item.notes}</p>}</td>
          <td>{item.proposal_source === 'vendor' ? 'Firma' : 'Müşteri'}</td>
          <td>{appointmentStatusLabels[item.status]}</td>
          <td><div className="operation-actions">
            {item.status === 'requested' && item.proposal_source === 'customer' && <>
              <button disabled={operation.busy} onClick={() => void changeStatus(item, 'confirmed')}>Onayla</button>
              <button disabled={operation.busy} onClick={() => void changeStatus(item, 'rejected')}>Reddet</button>
            </>}
            {needsPickupPlan && (canPlanPickup ? <button disabled={operation.busy} onClick={() => void operation.run(
              () => api('/api/orders/' + item.order_id + '/status?new_status=pickup_scheduled', token, 'PATCH'),
              'Alım planlandı. Taşıma Görevleri sekmesinden kurye ve araç atayabilirsiniz.',
            )}>Alımı Planla</button> : <span>Alım planı için firma sahibi veya yöneticisi gerekir.</span>)}
            {editable && <button disabled={operation.busy} onClick={() => {
              operation.reset(); setForm(item.id); setCancel(null)
            }}>Alternatif Öner</button>}
            {editable && (cancel === item.id ? <>
              <button disabled={operation.busy} onClick={() => void changeStatus(item, 'cancelled')}>İptali Onayla</button>
              <button disabled={operation.busy} onClick={() => setCancel(null)}>Vazgeç</button>
            </> : <button disabled={operation.busy} onClick={() => {
              operation.reset(); setCancel(item.id); setForm(null)
            }}>Randevuyu İptal Et</button>)}
          </div></td>
        </tr>
      })}</tbody>
    </table></div>)}
  </>
}

export default function RandevuYonetimi(props: Props) {
  const [section, setSection] = useState<'requests' | 'slots'>('requests')
  return <section className="content-card">
    <nav className="operation-tools" aria-label="Randevu bölümleri">
      <button aria-pressed={section === 'requests'} onClick={() => setSection('requests')}>Randevu Listesi</button>
      <button aria-pressed={section === 'slots'} onClick={() => setSection('slots')}>Saat Aralıkları</button>
    </nav>
    {section === 'requests' ? <AppointmentRequests {...props} /> : <FirmaSaatAraliklari token={props.token} vendorId={props.vendorId} />}
  </section>
}
