import { useRef, useState, type FormEvent } from 'react'
import { request } from './api'
import { LoadState, PageNav } from './AdminListControls'
import { pagePath, useAdminData, type Page } from './adminData'

const titles = { carpets: 'Halı Türleri', stains: 'Leke Türleri', extras: 'Ek Hizmetler', locations: 'İl ve İlçeler' }
type Kind = Exclude<keyof typeof titles, 'locations'>
type CatalogRow = { id: number; code: string; name: string; description: string | null; is_active: boolean; requires_description?: boolean }
type Location = { id: number; name: string }
type City = Location & { plate_code: string }

function useSave() {
  const lock = useRef(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function run(job: () => Promise<unknown>, done: () => void) {
    if (lock.current) return
    lock.current = true
    setBusy(true)
    setError('')
    try { await job(); done() }
    catch (failure) { setError(failure instanceof Error ? failure.message : 'Kayıt kaydedilemedi.') }
    finally { lock.current = false; setBusy(false) }
  }
  return { busy, error, run }
}

function CatalogForm({ kind, row, token, done, cancel }: { kind: Kind; row: CatalogRow | null; token: string; done: () => void; cancel: () => void }) {
  const [name, setName] = useState(row?.name ?? '')
  const [code, setCode] = useState(row?.code ?? '')
  const [description, setDescription] = useState(row?.description ?? '')
  const [active, setActive] = useState(row?.is_active ?? true)
  const [requiredDescription, setRequiredDescription] = useState(row?.requires_description ?? false)
  const save = useSave()
  function submit(event: FormEvent) {
    event.preventDefault()
    const path = '/api/admin/catalog/' + kind
    const body = { name: name.trim(), description: description.trim() || null, is_active: active,
      ...(kind === 'stains' ? { requires_description: requiredDescription } : {}), ...(!row ? { code: code.trim() } : {}) }
    void save.run(() => request(row ? path + '/' + row.id : path, token, row ? 'PUT' : 'POST', body), done)
  }
  return <form onSubmit={submit} className="api-detail"><fieldset disabled={save.busy}>
    <legend>{row ? 'Katalog kaydını düzenle' : 'Yeni katalog kaydı'}</legend>
    {save.error && <p role="alert">{save.error}</p>}
    {!row && <label>Kod <input required pattern="[a-z][a-z0-9_]*" maxLength={50} value={code} onChange={e => setCode(e.target.value)} /></label>}
    <label>Ad <input required minLength={2} maxLength={100} value={name} onChange={e => setName(e.target.value)} /></label>
    <label>Açıklama <textarea maxLength={2000} value={description} onChange={e => setDescription(e.target.value)} /></label>
    <label><input type="checkbox" checked={active} onChange={e => setActive(e.target.checked)} /> Aktif</label>
    {kind === 'stains' && <label><input type="checkbox" checked={requiredDescription} onChange={e => setRequiredDescription(e.target.checked)} /> Açıklama zorunlu</label>}
    <button disabled={name.trim().length < 2}>Kaydet</button> <button type="button" onClick={cancel}>Vazgeç</button>
  </fieldset></form>
}

function Catalog({ kind, token }: { kind: Kind; token: string }) {
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [active, setActive] = useState('')
  const [offset, setOffset] = useState(0)
  const [row, setRow] = useState<CatalogRow | null>()
  const [notice, setNotice] = useState('')
  const records = useAdminData<Page<CatalogRow>>(pagePath('/api/admin/catalog/' + kind, offset, { q: query, is_active: active }), token)
  return <>
    <form className="api-controls" onSubmit={e => { e.preventDefault(); setQuery(search.trim()); setOffset(0) }}>
      <label>Ad veya kod <input maxLength={100} value={search} onChange={e => setSearch(e.target.value)} /></label>
      <label>Durum <select value={active} onChange={e => { setActive(e.target.value); setOffset(0) }}>
        <option value="">Tümü</option><option value="true">Aktif</option><option value="false">Pasif</option>
      </select></label>
      <button>Ara</button><button type="button" disabled={records.loading} onClick={records.reload}>Yenile</button>
    </form>
    <LoadState {...records} retry={records.reload} />
    {notice && <p role="status">{notice}</p>}
    {records.data && <><button onClick={() => { setNotice(''); setRow(null) }}>Yeni Kayıt</button>
      {records.data.items.length === 0 ? <p>Katalog kaydı bulunamadı.</p> : <div className="api-table"><table>
        <thead><tr><th>Ad</th><th>Kod</th><th>Durum</th><th>İşlem</th></tr></thead>
        <tbody>{records.data.items.map(item => <tr key={item.id}><td>{item.name}</td><td>{item.code}</td><td>{item.is_active ? 'Aktif' : 'Pasif'}</td>
          <td><button onClick={() => { setNotice(''); setRow(item) }}>Düzenle</button></td></tr>)}</tbody>
      </table></div>}
      <PageNav offset={offset} more={records.data.has_more} onChange={setOffset} />
    </>}
    {row !== undefined && <CatalogForm key={row?.id ?? 'new'} kind={kind} row={row} token={token}
      cancel={() => setRow(undefined)} done={() => { setRow(undefined); setNotice('Katalog kaydı kaydedildi.'); records.reload() }} />}
  </>
}

type LocationEdit = { path: string; name: string; create: boolean; plate?: boolean; label: string }
function LocationForm({ edit, token, done, cancel }: { edit: LocationEdit; token: string; done: () => void; cancel: () => void }) {
  const [name, setName] = useState(edit.name)
  const [plate, setPlate] = useState('')
  const save = useSave()
  return <form className="api-detail" onSubmit={event => {
    event.preventDefault()
    void save.run(() => request(edit.path, token, edit.create ? 'POST' : 'PUT',
      { name: name.trim(), ...(edit.plate ? { plate_code: plate.trim() } : {}) }), done)
  }}><fieldset disabled={save.busy}><legend>{edit.label}</legend>
    {save.error && <p role="alert">{save.error}</p>}
    <label>Ad <input required minLength={2} maxLength={100} value={name} onChange={e => setName(e.target.value)} /></label>
    {edit.plate && <label>Plaka kodu <input required inputMode="numeric" maxLength={2} pattern="0[1-9]|[1-7][0-9]|8[01]" value={plate} onChange={e => setPlate(e.target.value)} /></label>}
    <button disabled={name.trim().length < 2}>Kaydet</button> <button type="button" onClick={cancel}>Vazgeç</button>
  </fieldset></form>
}

function Locations({ token }: { token: string }) {
  const [cityId, setCityId] = useState('')
  const [offset, setOffset] = useState(0)
  const [edit, setEdit] = useState<LocationEdit>()
  const [notice, setNotice] = useState('')
  const cities = useAdminData<City[]>('/api/locations/cities?limit=100', token)
  const districts = useAdminData<Location[]>(cityId ? pagePath('/api/locations/cities/' + cityId + '/districts', offset) : null, token)
  const selected = cities.data?.find(city => String(city.id) === cityId)
  const root = '/api/admin/locations'
  function open(value: LocationEdit) { setNotice(''); setEdit(value) }
  return <>
    <LoadState {...cities} retry={cities.reload} />
    {notice && <p role="status">{notice}</p>}
    {cities.data && <div className="api-controls">
      <label>İl <select value={cityId} onChange={e => { setCityId(e.target.value); setOffset(0); setEdit(undefined); setNotice('') }}>
        <option value="">İl seçin</option>{cities.data.map(city => <option value={city.id} key={city.id}>{city.plate_code} · {city.name}</option>)}
      </select></label>
      <button onClick={() => open({ path: root + '/cities', create: true, name: '', plate: true, label: 'Yeni il' })}>İl Ekle</button>
      {selected && <>
        <button onClick={() => open({ path: root + '/cities/' + cityId, create: false, name: selected.name, label: 'İl adını düzenle' })}>İli Düzenle</button>
        <button onClick={() => open({ path: root + '/cities/' + cityId + '/districts', create: true, name: '', label: 'Yeni ilçe' })}>İlçe Ekle</button>
      </>}
    </div>}
    {selected && <><LoadState {...districts} retry={districts.reload} />
      {districts.data && <>
        {districts.data.length === 0 && <p>Bu sayfada ilçe bulunamadı.</p>}
        <ul>{districts.data.map(item => <li key={item.id}>{item.name}{' '}
          <button onClick={() => open({ path: root + '/districts/' + item.id, create: false, name: item.name, label: 'İlçe adını düzenle' })}>Düzenle</button>
        </li>)}</ul>
        <PageNav offset={offset} more={districts.data.length === 25} onChange={setOffset} />
      </>}
    </>}
    {edit && <LocationForm key={edit.path} edit={edit} token={token} cancel={() => setEdit(undefined)}
      done={() => {
        if (edit.plate || !edit.path.includes('/districts')) cities.reload()
        else districts.reload()
        setEdit(undefined); setNotice('Konum kaydedildi.')
      }} />}
  </>
}

export default function IcerikYonetimi({ token }: { token: string }) {
  const [tab, setTab] = useState<keyof typeof titles>('carpets')
  return <section className="content-card"><h2>Katalog ve Konum Yönetimi</h2>
    <nav className="api-controls" aria-label="İçerik bölümleri">
      {(Object.keys(titles) as (keyof typeof titles)[]).map(kind => <button key={kind} aria-pressed={tab === kind} onClick={() => setTab(kind)}>{titles[kind]}</button>)}
    </nav>
    {tab === 'locations' ? <Locations token={token} /> : <Catalog key={tab} kind={tab} token={token} />}
  </section>
}
