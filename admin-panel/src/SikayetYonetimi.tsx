import OrderHistory from './OrderHistory'
import { useState, type FormEvent } from 'react'
import { LoadState, PageNav } from './AdminListControls'
import { dateTime, errorMessage, pagePath, useAdminData, type Page } from './adminData'
import { request } from './api'

type Case = { id: number; order_id: number; vendor_id: number; created_at: string }
type Complaint = Case & { category: string; description: string; status: string; resolution: string | null }
type Review = Case & {
  rating: number; review_text: string | null; reply: { body: string } | null
  moderation: { hidden: boolean; reason: string } | null
}
type Report = { id: number; review_id: number; reason: string; status: string; resolution: string | null; created_at: string }

const complaintStatuses: Record<string, string> = {
  open: 'Açık', under_review: 'İnceleniyor', resolved: 'Çözüldü', rejected: 'Reddedildi',
}
const reportStatuses: Record<string, string> = { pending: 'Bekliyor', resolved: 'Sonuçlandırıldı', dismissed: 'Reddedildi' }
const categories: Record<string, string> = {
  cleaning_quality: 'Temizlik kalitesi', carpet_damage: 'Halı hasarı', missing_item: 'Eksik parça',
  late_delivery: 'Geç teslimat', pricing: 'Fiyat', staff_behavior: 'Personel davranışı', other: 'Diğer',
}

function DecisionForm({ options, reasonRequired, onSave, onClose }: {
  options: Record<string, string>; reasonRequired: (value: string) => boolean
  onSave: (value: string, note: string) => Promise<unknown>; onClose: () => void
}) {
  const [value, setValue] = useState(Object.keys(options)[0])
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (busy || (reasonRequired(value) && !note.trim())) return
    setBusy(true)
    setError('')
    try {
      await onSave(value, note.trim())
      onClose()
    } catch (error) {
      setError(errorMessage(error))
    } finally {
      setBusy(false)
    }
  }

  return <form className="api-decision" onSubmit={submit}>
    <label>Karar<select value={value} onChange={(event) => setValue(event.target.value)}>
      {Object.entries(options).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
    </select></label>
    {reasonRequired(value) && <label>Gerekçe<textarea maxLength={2000} required value={note} onChange={(event) => setNote(event.target.value)} /></label>}
    {error && <p role="alert">{error}</p>}
    <div className="api-controls">
      <button disabled={busy || (reasonRequired(value) && !note.trim())} type="submit">Kararı Kaydet</button>
      <button disabled={busy} type="button" onClick={onClose}>Vazgeç</button>
    </div>
  </form>
}

function ComplaintHistory({ token, orderId }: { token: string; orderId: number }) {
  const [open, setOpen] = useState(false)
  return <>
    <button aria-expanded={open} onClick={() => setOpen(value => !value)}>{open ? 'Sipariş geçmişini kapat' : 'Sipariş geçmişini aç'}</button>
    {open && <OrderHistory token={token} id={orderId} />}
  </>
}

function ComplaintList({ token }: { token: string }) {
  const [status, setStatus] = useState('')
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState<number | null>(null)
  const list = useAdminData<Page<Complaint>>(pagePath('/api/admin/complaints', offset, { status }), token)
  return <>
    <div className="api-controls"><label>Şikâyet durumu
      <select value={status} onChange={(e) => { setStatus(e.target.value); setOffset(0); setSelected(null) }}>
        <option value="">Tümü</option>
        {Object.entries(complaintStatuses).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </select>
    </label></div>
    <LoadState {...list} retry={list.reload} />
    {list.data && <>
      {list.data.items.length === 0 && <p>Şikâyet bulunamadı.</p>}
      {list.data.items.map((item) => <article key={item.id} className="api-detail">
        <h3>{categories[item.category] ?? item.category} · Sipariş #{item.order_id}</h3>
        <p>{complaintStatuses[item.status] ?? item.status} · {dateTime(item.created_at)}</p>
        <p>{item.description}</p>
        <ComplaintHistory token={token} orderId={item.order_id} />
        {item.resolution && <p>Sonuç · {item.resolution}</p>}
        {selected === item.id ? <DecisionForm
          options={{ ...(item.status === 'open' ? { under_review: 'İncelemeye Al' } : {}), resolved: 'Çöz', rejected: 'Reddet' }}
          reasonRequired={(value) => value !== 'under_review'}
          onSave={async (value, note) => {
            await request('/api/admin/complaints/' + item.id, token, 'PATCH', {
              status: value, resolution: value === 'under_review' ? null : note,
            })
            list.reload()
          }}
          onClose={() => setSelected(null)}
        /> : ['open', 'under_review'].includes(item.status) && <button onClick={() => setSelected(item.id)}>Şikâyeti İşle</button>}
      </article>)}
      <PageNav offset={offset} more={list.data.has_more} onChange={(value) => { setOffset(value); setSelected(null) }} />
    </>}
  </>
}

function ReviewList({ token }: { token: string }) {
  const [hidden, setHidden] = useState('')
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState<number | null>(null)
  const list = useAdminData<Page<Review>>(pagePath('/api/admin/reviews', offset, { hidden }), token)
  return <>
    <div className="api-controls"><label>Yorum görünürlüğü
      <select value={hidden} onChange={(e) => { setHidden(e.target.value); setOffset(0); setSelected(null) }}>
        <option value="">Tümü</option><option value="false">Yayında</option><option value="true">Gizli</option>
      </select>
    </label></div>
    <LoadState {...list} retry={list.reload} />
    {list.data && <>
      {list.data.items.length === 0 && <p>Yorum bulunamadı.</p>}
      {list.data.items.map((item) => <article key={item.id} className="api-detail">
        <h3>Yorum #{item.id} · Sipariş #{item.order_id}</h3>
        <p>{item.rating}/5 · {item.moderation?.hidden ? 'Gizli' : 'Yayında'} · {dateTime(item.created_at)}</p>
        {item.review_text && <p>{item.review_text}</p>}
        {item.reply && <p>Firma cevabı · {item.reply.body}</p>}
        {item.moderation?.reason && <p>Gerekçe · {item.moderation.reason}</p>}
        {selected === item.id ? <DecisionForm
          options={item.moderation?.hidden ? { visible: 'Yeniden Yayımla' } : { hidden: 'Yorumu Gizle' }}
          reasonRequired={() => true}
          onSave={async (value, note) => {
            await request('/api/admin/reviews/' + item.id + '/moderation', token, 'PATCH', { hidden: value === 'hidden', reason: note })
            list.reload()
          }}
          onClose={() => setSelected(null)}
        /> : <button onClick={() => setSelected(item.id)}>{item.moderation?.hidden ? 'Yeniden Yayımla' : 'Yorumu Gizle'}</button>}
      </article>)}
      <PageNav offset={offset} more={list.data.has_more} onChange={(value) => { setOffset(value); setSelected(null) }} />
    </>}
  </>
}

function ReportList({ token }: { token: string }) {
  const [status, setStatus] = useState('pending')
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState<number | null>(null)
  const list = useAdminData<Page<Report>>(pagePath('/api/admin/review-reports', offset, { status }), token)
  return <>
    <div className="api-controls"><label>Bildirim durumu
      <select value={status} onChange={(e) => { setStatus(e.target.value); setOffset(0); setSelected(null) }}>
        <option value="">Tümü</option>
        {Object.entries(reportStatuses).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </select>
    </label></div>
    <LoadState {...list} retry={list.reload} />
    {list.data && <>
      {list.data.items.length === 0 && <p>Yorum bildirimi bulunamadı.</p>}
      {list.data.items.map((item) => <article key={item.id} className="api-detail">
        <h3>Bildirim #{item.id} · Yorum #{item.review_id}</h3>
        <p>{reportStatuses[item.status] ?? item.status} · {dateTime(item.created_at)}</p>
        <p>{item.reason}</p>
        {item.resolution && <p>Sonuç · {item.resolution}</p>}
        {selected === item.id ? <DecisionForm
          options={{ resolved: 'Sonuçlandır', dismissed: 'Reddet' }} reasonRequired={() => true}
          onSave={async (value, note) => {
            await request('/api/admin/review-reports/' + item.id, token, 'PATCH', { status: value, resolution: note })
            list.reload()
          }}
          onClose={() => setSelected(null)}
        /> : item.status === 'pending' && <button onClick={() => setSelected(item.id)}>Bildirimi İşle</button>}
      </article>)}
      <PageNav offset={offset} more={list.data.has_more} onChange={(value) => { setOffset(value); setSelected(null) }} />
    </>}
  </>
}

const sections = { 'Şikâyetler': ComplaintList, 'Yorumlar': ReviewList, 'Yorum Bildirimleri': ReportList }

export default function SikayetYonetimi({ token }: { token: string }) {
  const [section, setSection] = useState<keyof typeof sections>('Şikâyetler')
  const List = sections[section]
  return <section className="content-card">
    <h2>Şikâyetler ve Yorumlar</h2>
    <nav aria-label="İnceleme listeleri" className="api-controls">
      {(Object.keys(sections) as (keyof typeof sections)[]).map((label) =>
        <button key={label} aria-pressed={section === label} onClick={() => setSection(label)}>{label}</button>)}
    </nav>
    <List token={token} />
  </section>
}
