import { useCallback, useState } from 'react'
import { api } from './pricingApi'
import { ActionFeedback, LoadFeedback } from './OperationsFeedback'
import { readPages, useOperation, useOperationsData, vehicleStatusLabels, vehiclesPath, type Vehicle, type VehicleStatus } from './operationsApi'

function VehicleForm({ vehicle, token, vendorId, onSave, onClose, busy }: {
  vehicle?: Vehicle; token: string; vendorId: number; onSave: (action: () => Promise<unknown>) => void
  onClose: () => void; busy: boolean
}) {
  const [plate, setPlate] = useState(vehicle?.license_plate ?? '')
  const [brand, setBrand] = useState(vehicle?.brand ?? '')
  const [model, setModel] = useState(vehicle?.model ?? '')
  const [capacity, setCapacity] = useState(vehicle?.capacity_sqm ?? '')
  const [status, setStatus] = useState<VehicleStatus>(vehicle?.status ?? 'active')

  return <form className="operation-form" aria-label={vehicle ? 'Araç düzenleme' : 'Yeni araç'} onSubmit={(event) => {
    event.preventDefault()
    if (busy) return
    onSave(() => {
      const normalizedPlate = plate.replace(/\s+/g, '').toUpperCase()
      if (!/^[A-Z0-9]{4,20}$/.test(normalizedPlate)) throw new Error('Plaka 4–20 harf ve rakamdan oluşmalıdır.')
      return api(vehicle ? '/api/vehicles/' + vehicle.id : vehiclesPath(vendorId), token, vehicle ? 'PATCH' : 'POST', {
        license_plate: normalizedPlate, brand: brand.trim() || null, model: model.trim() || null,
        capacity_sqm: capacity || null, status,
      })
    })
  }}>
    <h3>{vehicle ? 'Aracı Düzenle' : 'Yeni Araç'}</h3>
    <label>Plaka<input required maxLength={30} value={plate} onChange={(e) => setPlate(e.target.value)} /></label>
    <label>Marka<input maxLength={60} value={brand} onChange={(e) => setBrand(e.target.value)} /></label>
    <label>Model<input maxLength={60} value={model} onChange={(e) => setModel(e.target.value)} /></label>
    <label>Kapasite (m²)<input type="number" min="0.001" max="9999999.999" step="0.001" value={capacity} onChange={(e) => setCapacity(e.target.value)} /></label>
    <label>Araç durumu<select value={status} onChange={(e) => setStatus(e.target.value as VehicleStatus)}>
      {Object.entries(vehicleStatusLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
    </select></label>
    <div className="operation-actions">
      <button type="submit" disabled={busy}>Aracı Kaydet</button>
      <button type="button" disabled={busy} onClick={onClose}>Vazgeç</button>
    </div>
  </form>
}

export default function FirmaAraclari({ token, vendorId }: { token: string; vendorId: number }) {
  const [selected, setSelected] = useState<number | 'new' | null>(null)
  const [archive, setArchive] = useState<number | null>(null)
  const [filter, setFilter] = useState('')
  const [showArchived, setShowArchived] = useState(false)
  const load = useCallback(() => readPages<Vehicle>(vehiclesPath(vendorId) + '?include_archived=' + String(showArchived), token),
    [vendorId, token, showArchived])
  const result = useOperationsData(load)
  const operation = useOperation(result.reload)
  const data = result.data
  const shown = data?.filter((vehicle) => !filter || vehicle.status === filter)
  const vehicle = data?.find((item) => item.id === selected)
  const close = () => { setSelected(null); operation.reset() }

  return <>
    <div className="operation-tools">
      <label>Durum filtresi<select value={filter} onChange={(e) => { setFilter(e.target.value); close(); setArchive(null) }}>
        <option value="">Tümü</option>{Object.entries(vehicleStatusLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </select></label>
      <label><span>Arşivlenenler</span><input type="checkbox" checked={showArchived} disabled={operation.busy} onChange={(e) => {
        setShowArchived(e.target.checked); close(); setArchive(null)
      }} /></label>
      <button disabled={operation.busy || !data} onClick={() => {
        operation.reset(); setSelected('new'); setArchive(null)
      }}>Yeni Araç</button>
      <button disabled={operation.busy || result.loading} onClick={result.reload}>Yenile</button>
    </div>
    {(selected === 'new' || vehicle) && <VehicleForm key={selected} vehicle={vehicle} token={token} vendorId={vendorId}
      busy={operation.busy} onClose={close} onSave={(action) => {
        void operation.run(action, vehicle ? 'Araç güncellendi.' : 'Araç kaydedildi.', close)
      }} />}
    <ActionFeedback {...operation} />
    <LoadFeedback {...result} />
    {shown && (shown.length === 0 ? <p>Araç bulunamadı.</p> : <div className="operation-table"><table>
      <thead><tr>{['Plaka', 'Marka ve model', 'Kapasite', 'Durum', 'İşlem'].map((label) => <th key={label} scope="col">{label}</th>)}</tr></thead>
      <tbody>{shown.map((item) => <tr key={item.id}>
        <th scope="row">{item.license_plate}</th><td>{[item.brand, item.model].filter(Boolean).join(' ') || '—'}</td>
        <td>{item.capacity_sqm === null ? '—' : item.capacity_sqm + ' m²'}</td>
        <td>{item.deleted_at ? 'Arşivde' : vehicleStatusLabels[item.status]}</td>
        <td>{!item.deleted_at && <div className="operation-actions">
          {archive === item.id ? <>
            <button disabled={operation.busy} onClick={() => void operation.run(
              () => api('/api/vehicles/' + item.id, token, 'DELETE'), 'Araç arşivlendi.', () => setArchive(null),
            )}>Arşivlemeyi Onayla</button>
            <button disabled={operation.busy} onClick={() => { setArchive(null); operation.reset() }}>Vazgeç</button>
          </> : <>
            <button disabled={operation.busy} onClick={() => { operation.reset(); setSelected(item.id); setArchive(null) }}>Düzenle</button>
            <button disabled={operation.busy} onClick={() => { close(); setArchive(item.id) }}>Arşivle</button>
          </>}
        </div>}</td>
      </tr>)}</tbody>
    </table></div>)}
  </>
}
