import { useEffect, useState, type FormEvent } from 'react'
import { request } from './api'

type Place = { id: number; name: string }
type FeeField = 'pickup_fee' | 'delivery_fee' | 'return_fee'
type AreaChanges = Partial<Record<FeeField, string> & { is_active: boolean }>
type Area = Record<FeeField, number> & {
  id: number
  city_id: number
  city_name: string
  district_id: number
  district_name: string
  is_active: boolean
  updated_at: string
}

const feeFields: { field: FeeField; label: string }[] = [
  { field: 'pickup_fee', label: 'Alım ücreti' },
  { field: 'delivery_fee', label: 'Teslim ücreti' },
  { field: 'return_fee', label: 'Geri teslim ücreti' },
]
const money = new Intl.NumberFormat('tr-TR', { style: 'currency', currency: 'TRY' })
const message = (error: unknown) => error instanceof Error ? error.message : 'İşlem tamamlanamadı.'
const feeValue = (text: string) => text.trim().replace(',', '.')
const validFee = (value: string) => /^\d{1,10}(?:\.\d{1,2})?$/.test(value)

async function listAll<T>(path: string, token?: string): Promise<T[]> {
  const limit = 200
  const records: T[] = []
  for (;;) {
    const page = await request<T[]>(`${path}?offset=${records.length}&limit=${limit}`, token)
    records.push(...page)
    if (page.length < limit) return records
  }
}

export default function ServiceAreaSettings({ vendorId, token, onBusyChange }: {
  vendorId: number
  token: string
  onBusyChange: (value: string) => void
}) {
  const endpoint = `/api/vendor-service-areas/vendor/${vendorId}`
  const [catalog, setCatalog] = useState<{ cities: Place[]; areas: Area[] }>()
  const [districts, setDistricts] = useState<{ cityId: number; places: Place[] }>()
  const [cityId, setCityId] = useState(0)
  const [districtId, setDistrictId] = useState(0)
  const [loadError, setLoadError] = useState('')
  const [districtError, setDistrictError] = useState('')
  const [notice, setNotice] = useState('')
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    let current = true
    Promise.all([listAll<Place>('/api/locations/cities'), listAll<Area>(endpoint, token)])
      .then(([cities, areas]) => { if (current) setCatalog({ cities, areas }) })
      .catch(error => { if (current) setLoadError(message(error)) })
    return () => { current = false }
  }, [endpoint, token])

  useEffect(() => {
    if (!cityId) return
    let current = true
    listAll<Place>(`/api/locations/cities/${cityId}/districts`)
      .then(places => { if (current) setDistricts({ cityId, places }) })
      .catch(error => { if (current) setDistrictError(message(error)) })
    return () => { current = false }
  }, [cityId])

  function selectPlace(city: number, district: number) {
    if (city !== cityId) {
      setDistricts(undefined)
      setDistrictError('')
    }
    setCityId(city)
    setDistrictId(district)
    setNotice('')
  }

  const area = catalog?.areas.find(row => row.district_id === districtId)
  const places = districts?.cityId === cityId ? districts.places : undefined

  async function save(changes: AreaChanges) {
    setSaving(true)
    setNotice('')
    onBusyChange('service-area')
    try {
      const saved = area
        ? await request<Area>(`/api/vendor-service-areas/${area.id}`, token, 'PATCH', changes)
        : await request<Area>(`${endpoint}/district/${districtId}`, token, 'PUT', changes)
      setCatalog(state => state && {
        ...state,
        areas: [...state.areas.filter(row => row.id !== saved.id), saved].sort((a, b) =>
          a.city_name.localeCompare(b.city_name, 'tr') || a.district_name.localeCompare(b.district_name, 'tr')),
      })
      setNotice(`${saved.district_name} bölgesinin ücretleri ve hizmet durumu kaydedildi.`)
    } finally {
      setSaving(false)
      onBusyChange('')
    }
  }

  return (
    <>
      <section className="content-card">
        <h2>Kayıtlı hizmet bölgeleri</h2>
        {loadError && <p role="alert">{loadError}</p>}
        {!catalog && !loadError && <p role="status">Hizmet bölgeleri yükleniyor…</p>}
        {catalog && (catalog.areas.length ? <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">İl / İlçe</th>
                {feeFields.map(({ field, label }) => <th key={field} scope="col">{label}</th>)}
                <th scope="col">Durum</th>
                <th scope="col">İşlem</th>
              </tr>
            </thead>
            <tbody>
              {catalog.areas.map(row => <tr key={row.id}>
                <td>{row.city_name} / {row.district_name}</td>
                {feeFields.map(({ field }) => <td key={field}>{money.format(row[field])}</td>)}
                <td><span className="badge">{row.is_active ? 'Aktif' : 'Pasif'}</span></td>
                <td><button type="button" className="secondary" disabled={saving}
                  onClick={() => selectPlace(row.city_id, row.district_id)}
                  aria-label={`${row.district_name} bölgesini düzenle`}>Düzenle</button></td>
              </tr>)}
            </tbody>
          </table>
        </div> : <p>Bu firma için hizmet bölgesi kaydı yok.</p>)}
      </section>
      {catalog && <section className="content-card">
        <h2>Bölge ve ücret ayarları</h2>
        {catalog.cities.length === 0 ? <p>İl ve ilçe kataloğunda henüz kayıt yok.</p> :
          <div className="demo-form">
            <label>İl
              <select value={cityId || ''} disabled={saving} onChange={event => selectPlace(Number(event.target.value), 0)}>
                <option value="">İl seçin</option>
                {catalog.cities.map(city => <option key={city.id} value={city.id}>{city.name}</option>)}
              </select>
            </label>
            <label>İlçe
              <select value={districtId || ''} disabled={saving || !places?.length}
                onChange={event => selectPlace(cityId, Number(event.target.value))}>
                <option value="">İlçe seçin</option>
                {places?.map(district => <option key={district.id} value={district.id}>{district.name}</option>)}
              </select>
            </label>
          </div>}
        {districtError && <p role="alert">{districtError}</p>}
        {!!cityId && !places && !districtError && <p role="status">İlçeler yükleniyor…</p>}
        {places?.length === 0 && <p>Bu il için katalogda ilçe kaydı yok.</p>}
        {notice && <p role="status">{notice}</p>}
        {!!districtId && (area || places?.some(place => place.id === districtId)) &&
          <AreaFeesForm key={`${districtId}:${area?.updated_at ?? ''}`} area={area} saving={saving} onSave={save} />}
      </section>}
    </>
  )
}

function AreaFeesForm({ area, saving, onSave }: {
  area?: Area
  saving: boolean
  onSave: (changes: AreaChanges) => Promise<void>
}) {
  const [fees, setFees] = useState({
    pickup_fee: String(area?.pickup_fee ?? 0),
    delivery_fee: String(area?.delivery_fee ?? 0),
    return_fee: String(area?.return_fee ?? 0),
  })
  const [active, setActive] = useState(area?.is_active ?? true)
  const [error, setError] = useState('')

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (saving) return
    const changes: AreaChanges = {}
    for (const { field, label } of feeFields) {
      const fee = feeValue(fees[field])
      if (!validFee(fee)) {
        setError(`${label} için sıfır ile 9.999.999.999,99 arasında, en fazla iki ondalıklı bir tutar girin.`)
        return
      }
      if (!area || Number(fee) !== area[field]) changes[field] = fee
    }
    if (!area || active !== area.is_active) changes.is_active = active
    setError('')
    if (!Object.keys(changes).length) return
    try {
      await onSave(changes)
    } catch (reason) {
      setError(message(reason))
    }
  }

  const unchanged = area && active === area.is_active &&
    feeFields.every(({ field }) => validFee(feeValue(fees[field])) && Number(feeValue(fees[field])) === area[field])

  return <form onSubmit={submit}>
    <fieldset className="service-area-fees demo-form" disabled={saving}>
      {feeFields.map(({ field, label }) => <label key={field}>{label} (₺)
        <input inputMode="decimal" required value={fees[field]} onChange={event => {
          setError('')
          setFees({ ...fees, [field]: event.target.value })
        }} />
      </label>)}
      <label>Hizmet durumu
        <select value={String(active)} onChange={event => setActive(event.target.value === 'true')}>
          <option value="true">Aktif</option>
          <option value="false">Pasif</option>
        </select>
      </label>
      <button disabled={unchanged}>{saving ? 'Kaydediliyor…' : area ? 'Değişiklikleri kaydet' : 'Bölge ekle'}</button>
    </fieldset>
    {error && <p role="alert">{error}</p>}
  </form>
}
