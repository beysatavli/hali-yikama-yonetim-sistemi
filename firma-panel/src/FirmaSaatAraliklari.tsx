import { useCallback, useState } from 'react'
import { api } from './pricingApi'
import { ActionFeedback, LoadFeedback } from './OperationsFeedback'
import {
  appointmentTypeLabels, readPages, slotLabel, slotsPath, useOperation, useOperationsData,
  type AppointmentType, type TimeSlot,
} from './operationsApi'

function NewSlot({ token, vendorId, onSave, onClose, busy }: {
  token: string; vendorId: number; onSave: (action: () => Promise<unknown>) => void; onClose: () => void; busy: boolean
}) {
  const [type, setType] = useState<AppointmentType>('pickup')
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [capacity, setCapacity] = useState('1')

  return <form className="operation-form" aria-label="Yeni saat aralığı" onSubmit={(event) => {
    event.preventDefault()
    void onSave(() => {
      const startsAt = new Date(start)
      const endsAt = new Date(end)
      if (!Number.isFinite(startsAt.getTime()) || !Number.isFinite(endsAt.getTime()) ||
        startsAt.getTime() <= Date.now() || endsAt <= startsAt) {
        throw new Error('Gelecekte başlayan ve bitişi başlangıcından sonra olan bir saat aralığı seçin.')
      }
      return api(slotsPath(vendorId), token, 'POST', {
        slot_type: type, starts_at: startsAt.toISOString(), ends_at: endsAt.toISOString(), max_appointments: Number(capacity),
      })
    })
  }}>
    <label>Randevu türü<select value={type} onChange={(e) => setType(e.target.value as AppointmentType)}>
      {Object.entries(appointmentTypeLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
    </select></label>
    <label>Başlangıç (yerel saat)<input type="datetime-local" required value={start} onChange={(e) => setStart(e.target.value)} /></label>
    <label>Bitiş (yerel saat)<input type="datetime-local" required value={end} onChange={(e) => setEnd(e.target.value)} /></label>
    <label>Kapasite<input type="number" min="1" max="2147483647" required value={capacity} onChange={(e) => setCapacity(e.target.value)} /></label>
    <div className="operation-actions">
      <button type="submit" disabled={busy}>Saat Aralığını Kaydet</button>
      <button type="button" disabled={busy} onClick={onClose}>Vazgeç</button>
    </div>
  </form>
}

export default function FirmaSaatAraliklari({ token, vendorId }: { token: string; vendorId: number }) {
  const [create, setCreate] = useState(false)
  const [edit, setEdit] = useState<number | null>(null)
  const [capacity, setCapacity] = useState('')
  const [filter, setFilter] = useState<AppointmentType | ''>('')
  const load = useCallback(() => readPages<TimeSlot>(slotsPath(vendorId) + '?include_unavailable=true', token), [vendorId, token])
  const result = useOperationsData(load)
  const operation = useOperation(result.reload)
  const slots = result.data?.filter((slot) => !filter || slot.slot_type === filter)
  const patchSlot = (id: number, body: { is_active?: boolean; max_appointments?: number }) =>
    api('/api/vendor-time-slots/' + id, token, 'PATCH', body)

  return <>
    <div className="operation-tools">
      <label>Randevu türü filtresi<select value={filter} onChange={(e) => { setFilter(e.target.value as AppointmentType | ''); setEdit(null) }}>
        <option value="">Tümü</option>
        {Object.entries(appointmentTypeLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </select></label>
      <button disabled={operation.busy || create} onClick={() => { operation.reset(); setCreate(true); setEdit(null) }}>Saat Aralığı Aç</button>
      <button disabled={operation.busy || result.loading} onClick={result.reload}>Yenile</button>
    </div>
    {create && <NewSlot token={token} vendorId={vendorId} busy={operation.busy} onClose={() => { setCreate(false); operation.reset() }}
      onSave={(action) => { void operation.run(action, 'Saat aralığı açıldı.', () => setCreate(false)) }} />}
    <ActionFeedback {...operation} />
    <LoadFeedback {...result} />
    {slots && (slots.length === 0 ? <p>Saat aralığı bulunamadı.</p> : <div className="operation-table"><table>
      <thead><tr><th scope="col">Tür</th><th scope="col">Saat aralığı</th><th scope="col">Kalan / toplam</th><th scope="col">Durum</th><th scope="col">İşlem</th></tr></thead>
      <tbody>{slots.map((slot) => <tr key={slot.id}>
        <th scope="row">{appointmentTypeLabels[slot.slot_type]} #{slot.id}</th>
        <td>{slotLabel(slot)}</td><td>{slot.remaining_capacity} / {slot.max_appointments}</td>
        <td>{slot.is_active ? 'Açık' : 'Kapalı'}</td>
        <td>{edit === slot.id ? <form className="operation-actions" onSubmit={(event) => {
          event.preventDefault()
          void operation.run(() => patchSlot(slot.id, { max_appointments: Number(capacity) }), 'Kapasite güncellendi.', () => setEdit(null))
        }}>
          <label>Kapasite<input type="number" required min={Math.max(1, slot.max_appointments - slot.remaining_capacity)}
            max="2147483647" value={capacity} onChange={(e) => setCapacity(e.target.value)} /></label>
          <button type="submit" disabled={operation.busy}>Kapasiteyi Kaydet</button>
          <button type="button" disabled={operation.busy} onClick={() => { setEdit(null); operation.reset() }}>Vazgeç</button>
        </form> : <div className="operation-actions">
          <button disabled={operation.busy || create} onClick={() => {
            operation.reset()
            setCapacity(String(slot.max_appointments))
            setEdit(slot.id)
          }}>Kapasiteyi Düzenle</button>
          <button disabled={operation.busy} onClick={() => void operation.run(
            () => patchSlot(slot.id, { is_active: !slot.is_active }), slot.is_active ? 'Saat aralığı kapatıldı.' : 'Saat aralığı açıldı.',
          )}>{slot.is_active ? 'Kapat' : 'Aç'}</button>
        </div>}</td>
      </tr>)}</tbody>
    </table></div>)}
  </>
}
