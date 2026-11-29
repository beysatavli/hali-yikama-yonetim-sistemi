import { useCallback, useState, type FormEvent } from 'react'
import { LoadFeedback, ActionFeedback } from './OperationsFeedback'
import { useOperation, useOperationsData } from './operationsApi'
import { durumEtiketi } from './orderStatus'
import { api } from './pricingApi'

type OrderItem = { id: number; declared_name: string; declared_carpet_type_id: number | null; declared_length_m: number | null; declared_width_m: number | null; declared_sqm: number | null; declared_has_stains: boolean | null; declared_condition_description: string | null; customer_note: string | null }
type CarpetType = { id: number; name: string }
type Inspection = { id: number; order_item_id: number; version_number: number; carpet_type_id: number; length_m: number; width_m: number; sqm: number | null; has_stains: boolean; condition_description: string | null; inspection_note: string | null; inspected_at: string | null }
type QuoteItem = { id: number; line_type: string; description: string; pricing_unit: string; quantity: number; unit_price: number; line_total: number; order_item_id: number | null; inspection_id: number | null; carpet_type_name: string | null; length_m: number | null; width_m: number | null }
type Quote = { id: number; version_number: number; quote_type: string; status: string; previous_quote_id: number | null; revision_reason: string | null; note: string | null; expires_at: string | null; items: QuoteItem[]; total_amount: number; decision: { decision: string; reason: string | null; total_amount: number; decided_at: string } | null }
type ExtraServicePrice = { price_id: number; extra_service_id: number; name: string; pricing_unit: string; unit_price: number; is_active: boolean }
type Order = { id: number; order_number: string; status: string; items: OrderItem[] }
type Details = { order: Order; inspections: Record<number, Inspection[]>; quotes: Quote[] }
type Act = (job: () => Promise<unknown>, success: string) => Promise<void>

const dateLabel = (value: string | null) => value === null ? '—' : new Date(value).toLocaleString('tr-TR', { dateStyle: 'short', timeStyle: 'short', timeZone: 'Europe/Istanbul' })
const label = (value: string) => ({
  draft: 'Taslak', sent: 'Gönderildi', withdrawn: 'Geri çekildi', accepted: 'Kabul edildi',
  rejected: 'Reddedildi', final: 'Kesin teklif', estimate: 'Ön fiyat',
} as Record<string, string>)[value] ?? value
const money = (value: number) => new Intl.NumberFormat('tr-TR', { style: 'currency', currency: 'TRY' }).format(value)
const number = (value: number) => value.toLocaleString('tr-TR', { maximumFractionDigits: 6 })

export default function FacilityWorkspace({ orderId, vendorId, token, roles, onBack }: {
  orderId: number; vendorId: number; token: string; roles: string[]; onBack: () => void
}) {
  const canQuote = roles.includes('vendor_owner') || roles.includes('vendor_manager')
  const canReceive = canQuote || roles.includes('operations_staff')
  const load = useCallback(async () => {
    const order = await api<Order>(`/api/orders/vendor/${vendorId}/${orderId}`, token)
    const [pairs, types, quotes, services] = await Promise.all([
      Promise.all(order.items.map(async (item) =>
        [item.id, await api<Inspection[]>(`/api/inspections/order-item/${item.id}`, token)] as const)),
      api<CarpetType[]>('/api/carpet-types/', token),
      canQuote ? api<Quote[]>(`/api/quotes/order/${orderId}`, token) : Promise.resolve([]),
      canQuote ? api<ExtraServicePrice[]>(`/api/extra-services/vendor/${vendorId}`, token) : Promise.resolve([]),
    ])
    return { order, inspections: Object.fromEntries(pairs), types, quotes, services: services.filter((item) => item.is_active) }
  }, [vendorId, orderId, token, canQuote])
  const result = useOperationsData(load)
  const action = useOperation(result.reload)
  const details = result.data
  const order = details?.order
  const changeStatus = (status: string) => api(`/api/orders/${orderId}/status?new_status=${status}`, token, 'PATCH')

  return <>
    <section className="content-card" aria-label="Tesis işlemleri">
      <h2>Tesis ve Kesin Teklif</h2>
      <div className="operation-actions">
        <button onClick={onBack} disabled={action.busy}>Siparişlere dön</button>
        <button onClick={result.reload} disabled={action.busy || result.loading}>Kayıtları yenile</button>
      </div>
      <LoadFeedback {...result} />
      <ActionFeedback {...action} />
      {order && <>
        <h3>{order.order_number}</h3>
        <p>{durumEtiketi(order.status)}</p>
        {order.status === 'picked_up' && canReceive &&
          <button disabled={action.busy} onClick={() => void action.run(() => changeStatus('at_facility'), 'Halılar tesise kabul edildi.')}>Tesise kabul et</button>}
        {order.status === 'at_facility' &&
          <button disabled={action.busy} onClick={() => void action.run(() => changeStatus('under_inspection'), 'Fiziksel kontrol başlatıldı.')}>Fiziksel kontrolü başlat</button>}
      </>}
    </section>
    {details?.order.items.map((item) => {
      const history = details.inspections[item.id] ?? []
      return <InspectionCard key={item.id + '-' + (history.at(-1)?.id ?? 0)} item={item} history={history} types={details.types}
        editable={details.order.status === 'under_inspection'} busy={action.busy}
        save={(body) => action.run(() => api(`/api/inspections/order-item/${item.id}`, token, 'POST', body), 'Fiziksel kontrol kaydedildi.')} />
    })}
    {canQuote && details && <QuoteEditor details={details} services={details.services} token={token} busy={action.busy} act={action.run} />}
  </>
}

function InspectionCard({ item, history, types, editable, busy, save }: {
  item: OrderItem; history: Inspection[]; types: CarpetType[]; editable: boolean; busy: boolean; save: (body: unknown) => Promise<void>
}) {
  const latest = history.at(-1)
  const [typeId, setTypeId] = useState(String(latest?.carpet_type_id || item.declared_carpet_type_id || ''))
  const [length, setLength] = useState(String(latest?.length_m ?? item.declared_length_m ?? ''))
  const [width, setWidth] = useState(String(latest?.width_m ?? item.declared_width_m ?? ''))
  const [stains, setStains] = useState(latest?.has_stains ?? item.declared_has_stains ?? false)
  const [condition, setCondition] = useState(latest?.condition_description ?? '')
  const [note, setNote] = useState(latest?.inspection_note ?? '')
  function submit(event: FormEvent) {
    event.preventDefault()
    void save({ carpet_type_id: Number(typeId), length_m: length, width_m: width, has_stains: stains, condition_description: condition.trim() || null, inspection_note: note.trim() || null })
  }
  return <section className="content-card">
    <h2>{item.declared_name} · Halı #{item.id}</h2>
    <p>Müşteri beyanı · {types.find(type => type.id === item.declared_carpet_type_id)?.name || 'Tür belirtilmedi'} · {item.declared_length_m ?? '—'} × {item.declared_width_m ?? '—'} m · {item.declared_sqm == null ? 'Alan belirtilmedi' : `${number(item.declared_sqm)} m²`}<br />
      Leke {item.declared_has_stains == null ? 'belirtilmedi' : item.declared_has_stains ? 'var' : 'yok'} · {item.declared_condition_description || 'Kondisyon belirtilmedi'}{item.customer_note && <><br />Müşteri notu · {item.customer_note}</>}</p>
    {latest && <p>Son kontrol v{latest.version_number} · {types.find(type => type.id === latest.carpet_type_id)?.name || `Tür #${latest.carpet_type_id}`} · {latest.length_m} × {latest.width_m} m · <strong>{latest.sqm === null ? '—' : number(latest.sqm) + ' m²'}</strong> · {latest.has_stains ? 'Leke var' : 'Leke yok'}</p>}
    {editable ? <form onSubmit={submit}><fieldset disabled={busy} className="facility-fieldset"><div className="operation-form">
      <label>Gerçek halı türü<select required value={typeId} onChange={event => setTypeId(event.target.value)}><option value="">Tür seçin</option>{types.map(type => <option key={type.id} value={type.id}>{type.name}</option>)}</select></label>
      <label>Uzunluk (m)<input type="number" min="0.001" max="99999.999" step="0.001" required value={length} onChange={event => setLength(event.target.value)} /></label>
      <label>Genişlik (m)<input type="number" min="0.001" max="99999.999" step="0.001" required value={width} onChange={event => setWidth(event.target.value)} /></label>
      <label>Leke durumu<select value={String(stains)} onChange={event => setStains(event.target.value === 'true')}><option value="false">Leke yok</option><option value="true">Leke var</option></select></label>
      <label>Kondisyon / hasar<input maxLength={2000} value={condition} onChange={event => setCondition(event.target.value)} /></label><label>Kontrol notu<input maxLength={2000} value={note} onChange={event => setNote(event.target.value)} /></label>
      <button>{latest ? 'Yeni kontrol sürümü kaydet' : 'Fiziksel kontrolü kaydet'}</button>
    </div></fieldset></form> : !latest && <p>Henüz fiziksel kontrol kaydı yok.</p>}
    {!!history.length && <details className="facility-history"><summary>Kontrol geçmişi ({history.length})</summary>{[...history].reverse().map(entry => <p key={entry.id}>v{entry.version_number} · {dateLabel(entry.inspected_at)} · {entry.length_m} × {entry.width_m} m · {entry.has_stains ? 'Leke var' : 'Leke yok'}<br />{entry.condition_description || 'Kondisyon notu yok'} · {entry.inspection_note || 'Kontrol notu yok'}</p>)}</details>}
  </section>
}

function QuoteEditor({ details, services, token, busy, act }: {
  details: Details; services: ExtraServicePrice[]; token: string; busy: boolean; act: Act
}) {
  const { order, inspections, quotes } = details
  const [note, setNote] = useState('')
  const [reason, setReason] = useState('')
  const [expires, setExpires] = useState('')
  const finals = quotes.filter(quote => quote.quote_type === 'final')
  const draft = finals.find(quote => quote.status === 'draft')
  const previous = finals.find(quote => quote.status === 'sent')
  const editable = ['under_inspection', 'awaiting_price_approval', 'price_rejected'].includes(order.status)
  const allInspected = order.items.length > 0 && order.items.every(item => inspections[item.id]?.length)
  const complete = draft && order.items.every(item => draft.items.some(line => line.line_type === 'washing' && line.order_item_id === item.id && line.inspection_id === inspections[item.id]?.at(-1)?.id))
  const stale = draft?.items.some(line => line.order_item_id && line.inspection_id !== inspections[line.order_item_id]?.at(-1)?.id)
  function create(event: FormEvent) {
    event.preventDefault()
    void act(() => api('/api/quotes/', token, 'POST', { order_id: order.id, quote_type: 'final', note: note.trim() || null, ...(previous ? { previous_quote_id: previous.id, revision_reason: reason.trim() } : {}) }), 'Teklif taslağı oluşturuldu. Kalemleri ekleyerek devam edebilirsiniz.')
  }
  return <>
    <section className="content-card"><h2>Kesin teklif hazırlama</h2>
      {!editable ? <p>Bu sipariş aşamasında yeni kesin teklif hazırlanamaz.</p> : !allInspected ? <p>Tekliften önce bütün halıların fiziksel kontrolünü kaydedin.</p> : draft ? <>
        <h3>Taslak v{draft.version_number} · #{draft.id}</h3><p>Taslak ve eklenen her kalem ayrı kaydedilir. Bu ekrana döndüğünüzde mevcut taslaktan devam edebilirsiniz. Hatalı kalemi kaldırıp yeniden ekleyin.</p>
        <QuoteLines quote={draft} busy={busy} remove={id => act(() => api(`/api/quotes/${draft.id}/items/${id}`, token, 'DELETE'), 'Taslak kalemi kaldırıldı.')} />
        <QuoteLineForm key={draft.id} order={order} inspections={inspections} draft={draft} services={services} busy={busy}
          add={body => act(() => api(`/api/quotes/${draft.id}/items`, token, 'POST', body), 'Teklif kalemi kaydedildi.')} />
        <form className="operation-form" onSubmit={event => { event.preventDefault(); void act(() => api(`/api/quotes/${draft.id}/send`, token, 'PATCH', { expires_at: expires ? new Date(expires).toISOString() : null }), 'Kesin teklif müşterinin onayına gönderildi.') }}>
          <label>Son geçerlilik zamanı (isteğe bağlı)<input type="datetime-local" value={expires} disabled={busy} onChange={event => setExpires(event.target.value)} /></label>
          <button disabled={busy || !complete || !!stale}>Teklifi müşteriye gönder</button>
        </form>{(!complete || stale) && <p>Göndermek için her halıya son kontrolüne bağlı yıkama kalemi ekleyin. Eski kontrole bağlı kalemleri kaldırıp güncel kontrolle ekleyin.</p>}
      </> : <form className="operation-form" onSubmit={create}>
        <label>Müşteriye teklif notu<input value={note} disabled={busy} onChange={event => setNote(event.target.value)} /></label>
        {previous && <label>v{previous.version_number} için revizyon gerekçesi<input required value={reason} disabled={busy} onChange={event => setReason(event.target.value)} /></label>}
        <button disabled={busy || (!!previous && !reason.trim())}>{previous ? 'Revize teklif taslağı oluştur' : 'Kesin teklif taslağı oluştur'}</button>
      </form>}
    </section>
    <section className="content-card"><h2>Teklif ve karar geçmişi</h2>{!quotes.length && <p>Henüz teklif yok.</p>}{quotes.map(quote => <details key={quote.id} className="facility-history" open={quote.id === finals[0]?.id && quote.status !== 'draft'}>
      <summary>{label(quote.quote_type)} v{quote.version_number} · {label(quote.status)} · {money(quote.total_amount)}{quote.decision ? ` · ${label(quote.decision.decision)}` : ''}</summary>
      {quote.previous_quote_id && <p>Önceki teklif #{quote.previous_quote_id} · {quote.revision_reason}</p>}{quote.note && <p>{quote.note}</p>}
      <QuoteLines quote={quote} busy={busy} />{quote.expires_at && <p>Geçerlilik · {dateLabel(quote.expires_at)}</p>}
      {quote.decision && <p>Müşteri kararı · {label(quote.decision.decision)} · {dateLabel(quote.decision.decided_at)} · {money(quote.decision.total_amount)}{quote.decision.reason && <><br />Gerekçe · {quote.decision.reason}</>}</p>}
    </details>)}</section>
  </>
}

function QuoteLines({ quote, busy, remove }: { quote: Quote; busy: boolean; remove?: (id: number) => Promise<void> }) {
  return <div className="operation-table"><table><thead><tr><th>Kalem / kontrol</th><th>Miktar × birim fiyat</th><th>Tutar</th>{remove && <th>İşlem</th>}</tr></thead><tbody>{quote.items.map(item => <tr key={item.id}>
    <td>{item.description}{item.order_item_id && <small>Halı #{item.order_item_id} · Kontrol #{item.inspection_id}<br />{item.carpet_type_name} · {item.length_m} × {item.width_m} m</small>}</td>
    <td>{number(item.quantity)} {({ per_sqm: 'm²', per_carpet: 'adet', per_stain: 'leke', fixed: 'sabit' } as Record<string, string>)[item.pricing_unit]} × {money(item.unit_price)}</td><td>{money(item.line_total)}</td>
    {remove && <td><button  disabled={busy} onClick={() => void remove(item.id)}>Kalemi kaldır</button></td>}
  </tr>)}</tbody></table><p><strong>Toplam {money(quote.total_amount)}</strong></p></div>
}

function QuoteLineForm({ order, inspections, draft, services, busy, add }: {
  order: Order; inspections: Record<number, Inspection[]>; draft: Quote; services: ExtraServicePrice[]; busy: boolean; add: (body: unknown) => Promise<void>
}) {
  const [kind, setKind] = useState('washing')
  const [itemId, setItemId] = useState(String(order.items[0]?.id || ''))
  const [serviceId, setServiceId] = useState('')
  const [description, setDescription] = useState('')
  const [unit, setUnit] = useState('per_carpet')
  const [quantity, setQuantity] = useState('1')
  const [price, setPrice] = useState('')
  const itemLine = ['washing', 'stain_treatment', 'extra_service'].includes(kind)
  const inspection = inspections[Number(itemId)]?.at(-1)
  const service = services.find(item => String(item.extra_service_id) === serviceId)
  const pricingUnit = !itemLine ? 'fixed' : kind === 'washing' ? 'per_sqm' : kind === 'extra_service' ? service?.pricing_unit || 'per_carpet' : unit
  const amount = pricingUnit === 'per_sqm' ? inspection?.sqm : ['fixed', 'per_carpet'].includes(pricingUnit) ? 1 : Number(quantity)
  const duplicate = kind === 'washing' && draft.items.some(item => item.order_item_id === Number(itemId) && item.line_type === 'washing')
  function submit(event: FormEvent) {
    event.preventDefault()
    void add({ line_type: kind, description: description.trim(), pricing_unit: pricingUnit, quantity: amount, unit_price: price,
      ...(itemLine ? { order_item_id: Number(itemId), inspection_id: inspection?.id } : {}), ...(kind === 'extra_service' ? { extra_service_id: Number(serviceId) } : {}) })
  }
  return <form onSubmit={submit}><fieldset disabled={busy} className="facility-fieldset"><legend>Teklif kalemi ekle</legend><div className="operation-form">
    <label>Kalem türü<select value={kind} onChange={event => { setKind(event.target.value); setPrice(''); setDescription('') }}>{Object.entries({ washing: 'Yıkama', stain_treatment: 'Leke işlemi', extra_service: 'Ek hizmet', pickup_fee: 'Alım ücreti', delivery_fee: 'Teslimat ücreti', return_fee: 'Geri teslimat ücreti', minimum_adjustment: 'Minimum tutar farkı' }).map(([value, name]) => <option key={value} value={value}>{name}</option>)}</select></label>
    {itemLine && <label>Halı<select required value={itemId} onChange={event => setItemId(event.target.value)}>{order.items.map(item => <option key={item.id} value={item.id}>{item.declared_name} · #{item.id}</option>)}</select></label>}
    {kind === 'extra_service' && <label>Ek hizmet<select required value={serviceId} onChange={event => { setServiceId(event.target.value); const selected = services.find(item => String(item.extra_service_id) === event.target.value); setPrice(String(selected?.unit_price ?? '')); setDescription(selected?.name || '') }}><option value="">Hizmet seçin</option>{services.map(item => <option key={item.price_id} value={item.extra_service_id}>{item.name}</option>)}</select></label>}
    {kind === 'stain_treatment' && <label>Fiyat birimi<select value={unit} onChange={event => setUnit(event.target.value)}><option value="per_carpet">Halı başına</option><option value="per_sqm">m² başına</option><option value="per_stain">Leke başına</option><option value="fixed">Sabit</option></select></label>}
    <label>Açıklama<input required value={description} onChange={event => setDescription(event.target.value)} /></label>
    <label>Miktar{pricingUnit === 'per_stain' ? <input required type="number" min="1" max="999999" step="1" value={quantity} onChange={event => setQuantity(event.target.value)} /> : <output>{amount == null ? 'Önce kontrol kaydedin' : `${number(amount)} ${pricingUnit === 'per_sqm' ? 'm²' : 'adet'}`}</output>}</label>
    <label>Birim fiyat (TL)<input required type="number" min="0" max="9999999999.99" step="0.01" value={price} onChange={event => setPrice(event.target.value)} /></label>
    <button disabled={(itemLine && !inspection) || amount == null || duplicate || !description.trim() || (kind === 'extra_service' && !service)}>Kalemi kaydet</button>
  </div>{duplicate && <p>Bu halı için yıkama kalemi zaten var. Değiştirmek için önce mevcut kalemi kaldırın.</p>}</fieldset></form>
}
