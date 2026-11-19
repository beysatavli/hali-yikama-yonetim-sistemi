import { useEffect, useRef, useState, type FormEvent } from 'react'
import { API_URL, ApiError, request } from './api'

const PHOTO_LIMIT = 10 * 1024 * 1024
const PHOTO_TYPES = ['image/jpeg', 'image/png', 'image/webp']
const phases: Record<string, string> = { customer: 'Müşteri', inspection: 'Fiziksel kontrol', before: 'İşlem öncesi', after: 'İşlem sonrası' }
type Photo = { id: number; phase: string; inspection_id: number | null; caption: string | null; original_name: string }
type Evidence = { photos: Photo[] }
type QuoteEvidence = { items: (Evidence & { order_item_id: number; inspection_id: number })[] }
type Act = (job: () => Promise<unknown>, success: string) => Promise<void>

export function ItemEvidence({ token, itemId, inspectionId, busy, act }: {
  token: string; itemId: number; inspectionId?: number; busy: boolean; act: Act
}) {
  const [open, setOpen] = useState(false)
  const [revision, setRevision] = useState(0)
  const [error, setError] = useState('')
  const form = useRef<HTMLFormElement>(null)
  const path = `/api/evidence/order-item/${itemId}`

  function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const body = new FormData(event.currentTarget)
    const file = body.get('file')
    if (!(file instanceof File) || !file.size || file.size > PHOTO_LIMIT || !PHOTO_TYPES.includes(file.type)) {
      setError('En fazla 10 MiB boyutunda JPEG, PNG veya WebP fotoğraf seçin.')
      return
    }
    if (!inspectionId) return
    setError('')
    if (!String(body.get('caption') ?? '').trim()) body.delete('caption')
    body.set('phase', 'inspection')
    body.set('inspection_id', String(inspectionId))
    void act(async () => {
      await request(`${path}/photos`, token, 'POST', body)
      form.current?.reset()
      setRevision(value => value + 1)
      setOpen(true)
    }, 'Kontrol fotoğrafı kaydedildi.')
  }

  return <>
    {inspectionId && <form ref={form} onSubmit={upload}>
      <fieldset className="facility-fieldset" disabled={busy}><legend>Kontrol fotoğrafı ekle</legend>
        <div className="demo-form">
          <label>Fotoğraf<input name="file" required type="file" accept={PHOTO_TYPES.join(',')} /></label>
          <label>Açıklama <input name="caption" maxLength={2000} /></label>
          <button>Fotoğrafı yükle</button>
        </div>
      </fieldset>
      {error && <p role="alert">{error}</p>}
    </form>}
    <button type="button" className="secondary" aria-expanded={open} onClick={() => setOpen(value => !value)}>
      {open ? 'Halı fotoğraflarını kapat' : 'Halı fotoğraflarını göster'}
    </button>
    {open && <EvidenceList key={revision} token={token} path={path} />}
  </>
}

export function PublishedEvidence({ token, quoteId }: { token: string; quoteId: number }) {
  const [open, setOpen] = useState(false)
  return <>
    <button type="button" className="secondary" aria-expanded={open} onClick={() => setOpen(value => !value)}>
      {open ? 'Teklif fotoğraflarını kapat' : 'Teklif fotoğraflarını göster'}
    </button>
    {open && <EvidenceList token={token} path={`/api/evidence/quote/${quoteId}`} published />}
  </>
}

function EvidenceList({ token, path, published = false }: { token: string; path: string; published?: boolean }) {
  const [result, setResult] = useState<Evidence | QuoteEvidence>()
  const [error, setError] = useState('')
  useEffect(() => {
    let current = true
    request<Evidence | QuoteEvidence>(path, token)
      .then(data => { if (current) setResult(data) })
      .catch(reason => { if (current) setError(reason.message) })
    return () => { current = false }
  }, [path, token])
  if (error) return <p role="alert">{error}</p>
  if (!result) return <p role="status">Fotoğraf kayıtları yükleniyor…</p>
  if (published && 'items' in result) return <div>
    {result.items.map(item => <div key={item.order_item_id}>
      <p>Halı #{item.order_item_id} · Kontrol #{item.inspection_id}</p>
      <PhotoList photos={item.photos} token={token} />
    </div>)}
  </div>
  return 'photos' in result && <PhotoList photos={result.photos} token={token} />
}

function PhotoList({ photos, token }: { photos: Photo[]; token: string }) {
  const [selected, setSelected] = useState<number>()
  if (!photos.length) return <p>Bu kayıt için fotoğraf yok.</p>
  return <ul>{photos.map(photo => <li key={photo.id}>
    <span>{phases[photo.phase] || photo.phase}{photo.inspection_id && ` · Kontrol #${photo.inspection_id}`} · {photo.caption || photo.original_name} </span>
    <button className="secondary" aria-expanded={selected === photo.id} type="button"
      onClick={() => setSelected(selected === photo.id ? undefined : photo.id)}>
      {selected === photo.id ? 'Fotoğrafı kapat' : 'Fotoğrafı görüntüle'}
    </button>
    {selected === photo.id && <PrivatePhoto id={photo.id} token={token} label={photo.caption || photo.original_name} />}
  </li>)}</ul>
}

function PrivatePhoto({ id, token, label }: { id: number; token: string; label: string }) {
  const [url, setUrl] = useState('')
  const [error, setError] = useState('')
  useEffect(() => {
    const abort = new AbortController()
    let objectUrl = ''
    async function load() {
      const response = await fetch(`${API_URL}/api/evidence/photos/${id}/content`, {
        headers: { Authorization: `Bearer ${token}` },
        cache: 'no-store', redirect: 'error', signal: abort.signal,
      })
      if (!response.ok || !PHOTO_TYPES.includes(response.headers.get('content-type') ?? '')) {
        throw new ApiError('Fotoğraf açılamadı. Oturumunuzu ve erişim yetkinizi kontrol edin.', response.status)
      }
      const blob = await response.blob()
      if (abort.signal.aborted) return
      objectUrl = URL.createObjectURL(blob)
      setUrl(objectUrl)
    }
    void load().catch(() => { if (!abort.signal.aborted) setError('Fotoğraf görüntülenemedi.') })
    return () => { abort.abort(); if (objectUrl) URL.revokeObjectURL(objectUrl) }
  }, [id, token])
  if (error) return <p role="alert">{error}</p>
  return url ? <img className="evidence-photo" src={url} alt={label} /> : <p role="status">Fotoğraf yükleniyor…</p>
}
