import { useCallback, useState, type FormEvent } from 'react'
import { ActionFeedback, LoadFeedback } from './OperationsFeedback'
import { useOperation, useOperationsData } from './operationsApi'
import { durumEtiketi } from './orderStatus'
import { api } from './pricingApi'

type Carpet = {
  order_item_id: number
  declared_name: string
  has_before_photo: boolean
  has_after_photo: boolean
  quality_result: string | null
}
type Operation = {
  order_id: number
  order_number: string
  status: string
  quote_accepted: boolean
  payment_verified: boolean
  allowed_next_statuses: string[]
  carpets: Carpet[]
}
type Queue = { items: Operation[]; has_more: boolean }

const pageSize = 25
const stages = ['under_inspection', 'awaiting_price_approval', 'awaiting_payment', 'paid', 'washing',
  'stain_treatment', 'washed', 'drying', 'quality_control', 'rework', 'packaged', 'ready_for_delivery']
const qualityLabels: Record<string, string> = {
  passed: 'Kalite kontrolünden geçti', rework_required: 'Yeniden işlem gerekli', failed: 'Kalite kontrolünden geçmedi',
}
const actionLabels: Record<string, string> = {
  washing: 'Yıkamayı başlat', stain_treatment: 'Leke işlemine al', washed: 'Yıkamayı tamamla',
  drying: 'Kurutmaya al', quality_control: 'Kalite kontrolüne al', rework: 'Yeniden işleme al',
  packaged: 'Paketlemeyi tamamla', ready_for_delivery: 'Teslime hazırla',
}

function QualityCheckForm({ carpet, busy, onSave }: {
  carpet: Carpet; busy: boolean; onSave: (check: object) => void
}) {
  const [status, setStatus] = useState('')
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const note = String(fields.get('notes') ?? '').trim()
    const reason = String(fields.get('rework_reason') ?? '').trim()
    if (status === 'rework_required' && !reason) return
    onSave({
      overall_result: status,
      odor_result: fields.get('odor_result'),
      moisture_result: fields.get('moisture_result'),
      physical_condition_result: fields.get('physical_condition_result'),
      stain_result: fields.get('stain_result'),
      fringe_result: fields.get('fringe_result'),
      extra_services_verified: fields.has('extra_services_verified'),
      notes: note || null,
      rework_reason: reason || null,
    })
  }
  return <form onSubmit={submit} aria-label={carpet.declared_name + ' kalite kontrolü'}>
    <fieldset className="operation-form" disabled={busy}>
      <legend>Kalite kontrolü · {carpet.declared_name}</legend>
      <label>Sonuç<select required value={status} onChange={(event) => setStatus(event.target.value)}>
        <option value="">Seçin</option>
        {Object.entries(qualityLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></label>
      <label>Koku<select name="odor_result" required defaultValue="">
        <option value="">Seçin</option><option value="acceptable">Uygun</option><option value="unacceptable">Uygun değil</option>
      </select></label>
      <label>Nem<select name="moisture_result" required defaultValue="">
        <option value="">Seçin</option><option value="dry">Kuru</option><option value="damp">Nemli</option>
      </select></label>
      <label>Fiziksel durum<select name="physical_condition_result" required defaultValue="">
        <option value="">Seçin</option><option value="unchanged">Değişiklik yok</option>
        <option value="new_damage">Yeni hasar</option><option value="needs_review">İnceleme gerekiyor</option>
      </select></label>
      <label>Leke kontrolü<select name="stain_result" defaultValue="not_applicable">
        <option value="not_applicable">Uygulanmadı</option><option value="removed">Giderildi</option>
        <option value="reduced">Azaldı</option><option value="unchanged">Değişmedi</option>
      </select></label>
      <label>Saçak kontrolü<select name="fringe_result" defaultValue="not_applicable">
        <option value="not_applicable">Uygulanmadı</option><option value="acceptable">Uygun</option>
        <option value="needs_repair">Onarım gerekiyor</option>
      </select></label>
      <label><span><input type="checkbox" name="extra_services_verified" /> Ek hizmetler doğrulandı</span></label>
      {status === 'rework_required' && <label>Yeniden işlem gerekçesi<textarea name="rework_reason" required maxLength={2000} /></label>}
      <label>Kalite notu<textarea name="notes" maxLength={2000} /></label>
      <button>Kalite kontrolünü kaydet</button>
    </fieldset>
  </form>
}

export default function YikamaOperasyonlari({ token, vendorId, roles }: {
  token: string; vendorId: number; roles: string[]
}) {
  const [status, setStatus] = useState('')
  const [offset, setOffset] = useState(0)
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [carpetId, setCarpetId] = useState<number | null>(null)
  const canCheck = roles.some((role) => ['vendor_owner', 'vendor_manager', 'quality_control'].includes(role))
  const load = useCallback(() => {
    const query = new URLSearchParams({ offset: String(offset), limit: String(pageSize) })
    if (status) query.set('status', status)
    return api<Queue>(`/api/orders/vendor/${vendorId}/operations?${query}`, token)
  }, [vendorId, token, status, offset])
  const queue = useOperationsData(load)
  const action = useOperation(queue.reload)
  const order = queue.data?.items.find((item) => item.order_id === selectedId)
  const activeCarpet = order?.carpets.find((carpet) => carpet.order_item_id === carpetId)

  function changePage(value: number) {
    setOffset(value); setSelectedId(null); setCarpetId(null); action.reset()
  }

  return <section className="content-card">
    <h2>Yıkama Operasyonları</h2>
    <div className="operation-tools">
      <label>Operasyon durumu<select value={status} disabled={action.busy} onChange={(event) => {
        setStatus(event.target.value); changePage(0)
      }}>
        <option value="">Tümü</option>
        {stages.map((value) => <option key={value} value={value}>{durumEtiketi(value)}</option>)}
      </select></label>
      <button onClick={queue.reload} disabled={action.busy || queue.loading}>Kuyruğu yenile</button>
    </div>
    <LoadFeedback {...queue} />
    <ActionFeedback {...action} />
    {queue.data && <>
      {queue.data.items.length === 0 ? <p>Operasyon kaydı bulunamadı.</p> : <div className="operation-table"><table>
        <thead><tr><th scope="col">Sipariş</th><th scope="col">Durum</th><th scope="col">Ödeme</th><th scope="col">İşlem</th></tr></thead>
        <tbody>{queue.data.items.map((item) => <tr key={item.order_id}>
          <th scope="row">{item.order_number}</th><td>{durumEtiketi(item.status)}</td>
          <td>{item.payment_verified ? 'Doğrulandı' : item.quote_accepted ? 'Ödeme bekleniyor' : 'Teklif onayı bekleniyor'}</td>
          <td><button disabled={action.busy} aria-expanded={selectedId === item.order_id}
            aria-label={item.order_number + ' operasyonunu aç'} onClick={() => {
              setSelectedId(item.order_id === selectedId ? null : item.order_id); setCarpetId(null); action.reset()
            }}>İncele</button></td>
        </tr>)}</tbody>
      </table></div>}
      <nav className="operation-tools" aria-label="Operasyon sayfaları">
        <button disabled={action.busy || offset === 0} onClick={() => changePage(offset - pageSize)}>Önceki</button>
        <span>Sayfa {Math.floor(offset / pageSize) + 1}</span>
        <button disabled={action.busy || !queue.data.has_more} onClick={() => changePage(offset + pageSize)}>Sonraki</button>
      </nav>
    </>}
    {order && <section aria-label="Sipariş operasyonu">
      <h3>{order.order_number} · {durumEtiketi(order.status)}</h3>
      <ul>{order.carpets.map((carpet) => <li key={carpet.order_item_id}>
        <p>{carpet.declared_name} · Önceki fotoğraf {carpet.has_before_photo ? 'kayıtlı' : 'bekliyor'}
          {' · '}Sonraki fotoğraf {carpet.has_after_photo ? 'kayıtlı' : 'bekliyor'}
          {carpet.quality_result ? ' · ' + (qualityLabels[carpet.quality_result] ?? carpet.quality_result) :
            order.status === 'quality_control' ? ' · Güncel kalite kaydı bekleniyor' : ''}</p>
        {canCheck && order.status === 'quality_control' && <button disabled={action.busy}
          onClick={() => setCarpetId(carpet.order_item_id)}>Kalite kontrolü gir · {carpet.declared_name}</button>}
      </li>)}</ul>
      {activeCarpet && order.status === 'quality_control' && <QualityCheckForm key={activeCarpet.order_item_id}
        carpet={activeCarpet} busy={action.busy} onSave={(check) => void action.run(
          () => api(`/api/order-items/${activeCarpet.order_item_id}/quality-checks`, token, 'POST', check),
          'Kalite kontrolü kaydedildi.', () => setCarpetId(null),
        )} />}
      <div className="operation-actions">
        {order.allowed_next_statuses.map((next) => <button key={next} disabled={action.busy}
          onClick={() => void action.run(
            () => api(`/api/orders/${order.order_id}/status?new_status=${encodeURIComponent(next)}`, token, 'PATCH'),
            'Sipariş durumu güncellendi.', () => setCarpetId(null),
          )}>{actionLabels[next] ?? durumEtiketi(next)}</button>)}
      </div>
    </section>}
  </section>
}
