import { useCallback, useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { ApiError, dateLabel, label, request } from './api'
import type { CarpetType, ExtraServicePrice, Inspection, Order, OrderItem, Quote, Session, Vendor } from './api'
import { ItemEvidence, PublishedEvidence } from './EvidencePhotos'

const money = (value: number) => new Intl.NumberFormat('tr-TR', { style: 'currency', currency: 'TRY' }).format(value)
const number = (value: number) => value.toLocaleString('tr-TR', { maximumFractionDigits: 6 })
const message = (error: unknown) => error instanceof Error ? error.message : 'İşlem tamamlanamadı.'
const stages = new Set(['picked_up', 'at_facility', 'under_inspection', 'awaiting_price_approval', 'price_rejected', 'awaiting_payment'])
type Details = { order: Order; inspections: Record<number, Inspection[]>; quotes: Quote[] }
type Act = (job: () => Promise<unknown>, success: string) => Promise<void>

export default function FacilityWorkspace({ session, vendor, onLogout, onBusyChange }: {
  session: Session; vendor: Vendor; onLogout: () => void; onBusyChange: (value: string) => void
}) {
  const [orders, setOrders] = useState<Order[]>([])
  const [selectedId, setSelectedId] = useState('')
  const [types, setTypes] = useState<CarpetType[]>([])
  const [services, setServices] = useState<ExtraServicePrice[]>([])
  const [details, setDetails] = useState<Details | null>(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const mutating = useRef(false)
  const requestVersion = useRef(0)
  const canQuote = vendor.roles.some(role => ['vendor_owner', 'vendor_manager'].includes(role))
  const canReceive = canQuote || vendor.roles.includes('operations_staff')
  const token = session.token
  const invalidateRequests = useCallback(() => { ++requestVersion.current }, [])

  const load = useCallback(async () => {
    const version = ++requestVersion.current
    const [allOrders, carpetTypes, extraServices] = await Promise.all([
      request<Order[]>(`/api/orders/vendor/${vendor.id}`, token),
      request<CarpetType[]>('/api/carpet-types/', token),
      canQuote ? request<ExtraServicePrice[]>(`/api/extra-services/vendor/${vendor.id}`, token) : Promise.resolve([]),
    ])
    const order = allOrders.find(item => String(item.id) === selectedId)
    let nextDetails: Details | null = null
    if (order) {
      const [pairs, quotes] = await Promise.all([
        Promise.all(order.items.map(async item => [item.id, await request<Inspection[]>(`/api/inspections/order-item/${item.id}`, token)] as const)),
        canQuote ? request<Quote[]>(`/api/quotes/order/${order.id}`, token) : Promise.resolve([]),
      ])
      nextDetails = { order, inspections: Object.fromEntries(pairs), quotes }
    }
    if (version === requestVersion.current) {
      setOrders(allOrders); setTypes(carpetTypes); setServices(extraServices.filter(item => item.is_active)); setDetails(nextDetails)
      setLoading(false)
    }
  }, [vendor.id, token, selectedId, canQuote])

  useEffect(() => {
    let alive = true
    let running = false
    const refresh = async () => {
      if (running || mutating.current) return
      running = true
      try { await load() }
      catch (reason) { if (alive) { setError(message(reason)); setLoading(false); if (reason instanceof ApiError && reason.status === 401) onLogout() } }
      finally { running = false }
    }
    const initial = window.setTimeout(() => { void refresh() }, 0)
    const timer = window.setInterval(() => { void refresh() }, 8000)
    return () => { alive = false; invalidateRequests(); window.clearTimeout(initial); window.clearInterval(timer) }
  }, [load, onLogout, invalidateRequests])

  const act: Act = async (job, success) => {
    if (mutating.current) return
    mutating.current = true; ++requestVersion.current
    setBusy(true); onBusyChange('facility'); setError(''); setNotice('')
    let succeeded = false
    try { await job(); succeeded = true; setNotice(success) }
    catch (reason) {
      setError(`${message(reason)} Kayıtları yenileyip mevcut taslağı kontrol edin.`)
      if (reason instanceof ApiError && reason.status === 401) onLogout()
    }
    finally {
      try { await load() }
      catch (reason) { setError(`${succeeded ? 'İşlem kaydedildi. ' : ''}Kayıtlar yenilenemedi. ${message(reason)}`) }
      mutating.current = false; setBusy(false); onBusyChange('')
    }
  }
  const changeStatus = (status: string) => request(`/api/orders/${selectedId}/status?new_status=${status}`, token, 'PATCH', {})
  const order = details?.order
  const relevant = orders.filter(item => stages.has(item.status) || String(item.id) === selectedId)

  return <>
    <section className="content-card">
      <h2>Tesise kabul ve kesin teklif</h2>
      <p>Halıları tesise kabul edin, gerçek ölçü ve kondisyonu kaydedin. Firma sahibi veya yöneticisi kontrol kayıtlarına bağlı teklifi müşteriye gönderebilir.</p>
      <div className="toolbar"><label>Sipariş <select aria-label="Tesis siparişi" value={selectedId} disabled={busy} onChange={event => { ++requestVersion.current; setDetails(null); setError(''); setNotice(''); setSelectedId(event.target.value); setLoading(true) }}>
        <option value="">Sipariş seçin</option>{relevant.map(item => <option key={item.id} value={item.id}>#{item.id} · {item.addresses[0]?.recipient_name} · {label(item.status)}</option>)}
      </select></label><button className="secondary" disabled={busy || loading} onClick={() => void act(async () => {}, 'Kayıtlar yenilendi.')}>Kayıtları yenile</button></div>
      {!loading && !relevant.length && <p>Tesise kabul veya teklif aşamasında sipariş bulunmuyor.</p>}
    </section>
    {error && <div className="alert error" role="alert">{error}</div>}{notice && <div className="alert success" role="status">{notice}</div>}
    {loading && <section className="content-card" role="status">Tesis kayıtları yükleniyor…</section>}
    {!loading && order && details && <>
      <section className="content-card"><div className="toolbar"><h2>Sipariş #{order.id}</h2><span className="badge">{label(order.status)}</span></div>
        {order.status === 'picked_up' && (canReceive ? <button disabled={busy} onClick={() => void act(() => changeStatus('at_facility'), 'Halılar tesise kabul edildi.')}>Tesise kabul et</button> : <p>Tesise kabul işlemini firma yöneticisi veya operasyon personeli yapmalı.</p>)}
        {order.status === 'at_facility' && <button disabled={busy} onClick={() => void act(() => changeStatus('under_inspection'), 'Fiziksel kontrol başlatıldı.')}>Fiziksel kontrolü başlat</button>}
        {order.status === 'awaiting_price_approval' && <p>Müşterinin fiyat kararı bekleniyor. Yeni teklif gerekiyorsa gerekçeli bir revizyon hazırlayın.</p>}
        {order.status === 'awaiting_payment' && <p>Müşteri fiyatı kabul etti. Ödeme doğrulandıktan sonra işlem aşamasına geçilebilir.</p>}
        {order.status === 'price_rejected' && <p>Müşteri fiyatı reddetti. Halılara işlem uygulamayın. Gerekçeli teklif revizyonu veya geri teslimat planlanmalı.</p>}
      </section>
      {order.items.map(item => {
        const history = details.inspections[item.id] || []
        const latest = history.at(-1)
        return <InspectionCard key={`${item.id}-${latest?.id || 0}`} item={item} history={history} types={types} editable={order.status === 'under_inspection'} busy={busy}
          save={body => act(() => request(`/api/inspections/order-item/${item.id}`, token, 'POST', body), 'Fiziksel kontrol yeni sürüm olarak kaydedildi.')}>
          <ItemEvidence token={token} itemId={item.id} inspectionId={order.status === 'under_inspection' ? latest?.id : undefined}
            canRecord={latest?.inspected_by === session.user.id} busy={busy} act={act} />
        </InspectionCard>
      })}
      {canQuote ? <QuoteEditor key={order.id} details={details} services={services} token={token} busy={busy} act={act} /> : <section className="content-card"><p>Kesin teklif hazırlama ve gönderme yetkisi firma sahibi ve yöneticisindedir.</p></section>}
    </>}
  </>
}

function InspectionCard({ item, history, types, editable, busy, save, children }: {
  item: OrderItem; history: Inspection[]; types: CarpetType[]; editable: boolean; busy: boolean; save: (body: unknown) => Promise<void>; children: import('react').ReactNode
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
    {latest && <p>Son kontrol v{latest.version_number} · {types.find(type => type.id === latest.carpet_type_id)?.name || `Tür #${latest.carpet_type_id}`} · {latest.length_m} × {latest.width_m} m · <strong>{number(latest.sqm)} m²</strong> · {latest.has_stains ? 'Leke var' : 'Leke yok'}</p>}
    {editable ? <form onSubmit={submit}><fieldset disabled={busy} className="facility-fieldset"><div className="demo-form">
      <label>Gerçek halı türü<select required value={typeId} onChange={event => setTypeId(event.target.value)}><option value="">Tür seçin</option>{types.map(type => <option key={type.id} value={type.id}>{type.name}</option>)}</select></label>
      <label>Uzunluk (m)<input type="number" min="0.001" max="99999.999" step="0.001" required value={length} onChange={event => setLength(event.target.value)} /></label>
      <label>Genişlik (m)<input type="number" min="0.001" max="99999.999" step="0.001" required value={width} onChange={event => setWidth(event.target.value)} /></label>
      <label>Leke durumu<select value={String(stains)} onChange={event => setStains(event.target.value === 'true')}><option value="false">Leke yok</option><option value="true">Leke var</option></select></label>
      <label>Kondisyon / hasar<input value={condition} onChange={event => setCondition(event.target.value)} /></label><label>Kontrol notu<input value={note} onChange={event => setNote(event.target.value)} /></label>
      <button>{latest ? 'Yeni kontrol sürümü kaydet' : 'Fiziksel kontrolü kaydet'}</button>
    </div></fieldset></form> : !latest && <p>Henüz fiziksel kontrol kaydı yok.</p>}
    {!!history.length && <details className="facility-history"><summary>Kontrol geçmişi ({history.length})</summary>{[...history].reverse().map(entry => <p key={entry.id}>v{entry.version_number} · {dateLabel(entry.inspected_at)} · {entry.length_m} × {entry.width_m} m · {entry.has_stains ? 'Leke var' : 'Leke yok'}<br />{entry.condition_description || 'Kondisyon notu yok'} · {entry.inspection_note || 'Kontrol notu yok'}</p>)}</details>}
    {children}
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
    void act(() => request('/api/quotes/', token, 'POST', { order_id: order.id, quote_type: 'final', note: note.trim() || null, ...(previous ? { previous_quote_id: previous.id, revision_reason: reason.trim() } : {}) }), 'Teklif taslağı oluşturuldu. Kalemleri ekleyerek devam edebilirsiniz.')
  }
  return <>
    <section className="content-card"><h2>Kesin teklif hazırlama</h2>
      {!editable ? <p>Bu sipariş aşamasında yeni kesin teklif hazırlanamaz.</p> : !allInspected ? <p>Tekliften önce bütün halıların fiziksel kontrolünü kaydedin.</p> : draft ? <>
        <h3>Taslak v{draft.version_number} · #{draft.id}</h3><p>Taslak ve eklenen her kalem ayrı kaydedilir. Bu ekrana döndüğünüzde mevcut taslaktan devam edebilirsiniz. Hatalı kalemi kaldırıp yeniden ekleyin.</p>
        <QuoteLines quote={draft} busy={busy} remove={id => act(() => request(`/api/quotes/${draft.id}/items/${id}`, token, 'DELETE'), 'Taslak kalemi kaldırıldı.')} />
        <QuoteLineForm key={draft.id} order={order} inspections={inspections} draft={draft} services={services} busy={busy}
          add={body => act(() => request(`/api/quotes/${draft.id}/items`, token, 'POST', body), 'Teklif kalemi kaydedildi.')} />
        <form className="demo-form" onSubmit={event => { event.preventDefault(); void act(() => request(`/api/quotes/${draft.id}/send`, token, 'PATCH', { expires_at: expires ? new Date(expires).toISOString() : null }), 'Kesin teklif müşterinin onayına gönderildi.') }}>
          <label>Son geçerlilik zamanı (isteğe bağlı)<input type="datetime-local" value={expires} disabled={busy} onChange={event => setExpires(event.target.value)} /></label>
          <button disabled={busy || !complete || !!stale}>Teklifi müşteriye gönder</button>
        </form>{(!complete || stale) && <p>Göndermek için her halıya son kontrolüne bağlı yıkama kalemi ekleyin. Eski kontrole bağlı kalemleri kaldırıp güncel kontrolle ekleyin.</p>}
      </> : <form className="demo-form" onSubmit={create}>
        <label>Müşteriye teklif notu<input value={note} disabled={busy} onChange={event => setNote(event.target.value)} /></label>
        {previous && <label>v{previous.version_number} için revizyon gerekçesi<input required value={reason} disabled={busy} onChange={event => setReason(event.target.value)} /></label>}
        <button disabled={busy || (!!previous && !reason.trim())}>{previous ? 'Revize teklif taslağı oluştur' : 'Kesin teklif taslağı oluştur'}</button>
      </form>}
    </section>
    <section className="content-card"><h2>Teklif ve karar geçmişi</h2>{!quotes.length && <p>Henüz teklif yok.</p>}{quotes.map(quote => <details key={quote.id} className="facility-history" open={quote.id === finals[0]?.id && quote.status !== 'draft'}>
      <summary>{label(quote.quote_type)} v{quote.version_number} · {label(quote.status)} · {money(quote.total_amount)}{quote.decision ? ` · ${label(quote.decision.decision)}` : ''}</summary>
      {quote.previous_quote_id && <p>Önceki teklif #{quote.previous_quote_id} · {quote.revision_reason}</p>}{quote.note && <p>{quote.note}</p>}
      <QuoteLines quote={quote} busy={busy} />{quote.expires_at && <p>Geçerlilik · {dateLabel(quote.expires_at)}</p>}
      {quote.quote_type === 'final' && ['sent', 'withdrawn'].includes(quote.status) && <PublishedEvidence quoteId={quote.id} token={token} />}
      {quote.decision && <p>Müşteri kararı · {label(quote.decision.decision)} · {dateLabel(quote.decision.decided_at)} · {money(quote.decision.total_amount)}{quote.decision.reason && <><br />Gerekçe · {quote.decision.reason}</>}</p>}
    </details>)}</section>
  </>
}

function QuoteLines({ quote, busy, remove }: { quote: Quote; busy: boolean; remove?: (id: number) => Promise<void> }) {
  return <div className="table-wrap"><table><thead><tr><th>Kalem / kontrol</th><th>Miktar × birim fiyat</th><th>Tutar</th>{remove && <th>İşlem</th>}</tr></thead><tbody>{quote.items.map(item => <tr key={item.id}>
    <td>{item.description}{item.order_item_id && <small>Halı #{item.order_item_id} · Kontrol #{item.inspection_id}<br />{item.carpet_type_name} · {item.length_m} × {item.width_m} m</small>}</td>
    <td>{number(item.quantity)} {({ per_sqm: 'm²', per_carpet: 'adet', per_stain: 'leke', fixed: 'sabit' } as Record<string, string>)[item.pricing_unit]} × {money(item.unit_price)}</td><td>{money(item.line_total)}</td>
    {remove && <td><button className="secondary" disabled={busy} onClick={() => void remove(item.id)}>Kalemi kaldır</button></td>}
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
  return <form onSubmit={submit}><fieldset disabled={busy} className="facility-fieldset"><legend>Teklif kalemi ekle</legend><div className="demo-form">
    <label>Kalem türü<select value={kind} onChange={event => { setKind(event.target.value); setPrice(''); setDescription('') }}>{Object.entries({ washing: 'Yıkama', stain_treatment: 'Leke işlemi', extra_service: 'Ek hizmet', pickup_fee: 'Alım ücreti', delivery_fee: 'Teslimat ücreti', return_fee: 'Geri teslimat ücreti', minimum_adjustment: 'Minimum tutar farkı' }).map(([value, name]) => <option key={value} value={value}>{name}</option>)}</select></label>
    {itemLine && <label>Halı<select required value={itemId} onChange={event => setItemId(event.target.value)}>{order.items.map(item => <option key={item.id} value={item.id}>{item.declared_name} · #{item.id}</option>)}</select></label>}
    {kind === 'extra_service' && <label>Ek hizmet<select required value={serviceId} onChange={event => { setServiceId(event.target.value); const selected = services.find(item => String(item.extra_service_id) === event.target.value); setPrice(String(selected?.unit_price ?? '')); setDescription(selected?.name || '') }}><option value="">Hizmet seçin</option>{services.map(item => <option key={item.price_id} value={item.extra_service_id}>{item.name}</option>)}</select></label>}
    {kind === 'stain_treatment' && <label>Fiyat birimi<select value={unit} onChange={event => setUnit(event.target.value)}><option value="per_carpet">Halı başına</option><option value="per_sqm">m² başına</option><option value="per_stain">Leke başına</option><option value="fixed">Sabit</option></select></label>}
    <label>Açıklama<input required value={description} onChange={event => setDescription(event.target.value)} /></label>
    <label>Miktar{pricingUnit === 'per_stain' ? <input required type="number" min="1" max="999999" step="1" value={quantity} onChange={event => setQuantity(event.target.value)} /> : <output>{amount == null ? 'Önce kontrol kaydedin' : `${number(amount)} ${pricingUnit === 'per_sqm' ? 'm²' : 'adet'}`}</output>}</label>
    <label>Birim fiyat (TL)<input required type="number" min="0" max="9999999999.99" step="0.01" value={price} onChange={event => setPrice(event.target.value)} /></label>
    <button disabled={(itemLine && !inspection) || duplicate || !description.trim() || (kind === 'extra_service' && !service)}>Kalemi kaydet</button>
  </div>{duplicate && <p>Bu halı için yıkama kalemi zaten var. Değiştirmek için önce mevcut kalemi kaldırın.</p>}</fieldset></form>
}
