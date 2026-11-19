import { useEffect, useState, type FormEvent } from 'react'
import { request } from './api'
import { money, normalizePrice } from './pricingMoney'

const categories = { carpets: 'Halı Türleri', stains: 'Leke Çıkarma', extras: 'Ek Hizmetler' } as const
const units = { per_sqm: 'm² başına', per_carpet: 'Halı başına', per_stain: 'Leke başına', fixed: 'Sabit' } as const
type Category = keyof typeof categories
type Unit = keyof typeof units
type CatalogItem = { id: number; name: string }
type Price = {
  id: number
  catalog_id: number
  name: string
  catalog_active: boolean
  unit_price: number | null
  pricing_unit: Unit
  is_active: boolean
}
type Pricing = { catalog: CatalogItem[]; prices: Price[] }
type Props = { token: string; vendorId: number; onBusyChange: (busy: string) => void }

export default function HaliFiyatYonetimi(props: Props) {
  const [category, setCategory] = useState<Category>('carpets')
  const [busy, setBusy] = useState(false)

  function onBusyChange(value: string) {
    setBusy(Boolean(value))
    props.onBusyChange(value)
  }

  return <section className="content-card">
    <h2>Firma tarifeleri</h2>
    <div className="toolbar" role="group" aria-label="Tarife kategorileri">
      {Object.entries(categories).map(([key, label]) =>
        <button key={key} className={key === category ? '' : 'secondary'} aria-pressed={key === category}
          disabled={busy} onClick={() => setCategory(key as Category)}>{label}</button>)}
    </div>
    <TariffCategory key={category} {...props} category={category} onBusyChange={onBusyChange} />
  </section>
}

function TariffCategory({ token, vendorId, category, onBusyChange }: Props & { category: Category }) {
  const path = `/api/vendor-pricing/${vendorId}/${category}`
  const [pricing, setPricing] = useState<Pricing>()
  const [editing, setEditing] = useState<Price | 'new' | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  useEffect(() => {
    let current = true
    request<Pricing>(path, token)
      .then(data => { if (current) setPricing(data) })
      .catch(reason => { if (current) setError(reason.message) })
    return () => { current = false }
  }, [path, token])

  const available = pricing?.catalog.filter(item => !pricing.prices.some(price => price.catalog_id === item.id)) ?? []

  async function change(operation: (data: Pricing) => Promise<Price[]>, success: string) {
    if (!pricing || busy) return
    setBusy(true)
    onBusyChange('tariff')
    setError('')
    setNotice('')
    try {
      setPricing({ ...pricing, prices: await operation(pricing) })
      setEditing(null)
      setNotice(success)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Tarife kaydedilemedi.')
    } finally {
      setBusy(false)
      onBusyChange('')
    }
  }

  function save(catalogId: number, amount: string, unit: Unit) {
    if (!editing) return
    void change(async data => {
      if (editing === 'new') {
        const created = await request<Price>(path, token, 'POST', { catalog_id: catalogId, unit_price: amount, pricing_unit: unit })
        return [...data.prices, created].sort((a, b) => a.name.localeCompare(b.name, 'tr'))
      }
      const body = {
        ...(editing.unit_price !== Number(amount) ? { unit_price: amount } : {}),
        ...(editing.pricing_unit !== unit ? { pricing_unit: unit } : {}),
      }
      if (!Object.keys(body).length) return data.prices
      const saved = await request<Price>(`${path}/${editing.id}`, token, 'PATCH', body)
      return data.prices.map(price => price.id === saved.id ? saved : price)
    }, 'Tarife kaydedildi.')
  }

  function setStatus(price: Price) {
    void change(async data => {
      const saved = await request<Price>(`${path}/${price.id}`, token, 'PATCH', { is_active: !price.is_active })
      return data.prices.map(row => row.id === saved.id ? saved : row)
    }, price.is_active ? 'Tarife pasifleştirildi.' : 'Tarife etkinleştirildi.')
  }

  function remove(price: Price) {
    if (!window.confirm(`${price.name} tarifesi silinsin mi?`)) return
    void change(async data => {
      await request(`${path}/${price.id}`, token, 'DELETE')
      return data.prices.filter(row => row.id !== price.id)
    }, 'Tarife silindi.')
  }

  return <>
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {!pricing && !error && <p role="status">Tarifeler yükleniyor…</p>}
    {pricing && <>
      {pricing.prices.length > 0 ? <div className="table-wrap">
        <table>
          <thead><tr><th scope="col">Tarife</th><th scope="col">Birim</th>
            <th scope="col">Birim fiyatı</th><th scope="col">Durum</th><th scope="col">İşlem</th></tr></thead>
          <tbody>{pricing.prices.map(price => <tr key={price.id}>
            <td>{price.name}</td>
            <td>{units[price.pricing_unit]}</td>
            <td>{price.unit_price === null ? 'Geçersiz tutar' : money.format(price.unit_price)}</td>
            <td>{!price.catalog_active ? 'Katalog pasif' : price.is_active ? 'Aktif' : 'Pasif'}</td>
            <td><div className="toolbar">
              <button className="secondary" type="button" disabled={busy}
                aria-label={`${price.name} tarifesini düzenle`}
                onClick={() => { setEditing(price); setError(''); setNotice('') }}>Düzenle</button>
              <button className="secondary" type="button"
                disabled={busy || (!price.is_active && (!price.catalog_active || price.unit_price === null))}
                onClick={() => setStatus(price)}>{price.is_active ? 'Pasifleştir' : 'Etkinleştir'}</button>
              <button className="secondary" type="button" disabled={busy} onClick={() => remove(price)}>Sil</button>
            </div></td>
          </tr>)}</tbody>
        </table>
      </div> : <p>Bu kategoride kayıtlı tarife yok.</p>}
      {editing ? <TariffForm key={editing === 'new' ? 'new' : editing.id} category={category}
        price={editing === 'new' ? undefined : editing} available={available} busy={busy}
        onCancel={() => { setEditing(null); setError('') }} onSave={save} /> :
        <div className="demo-form">
          <button type="button" disabled={busy || !available.length}
            onClick={() => { setEditing('new'); setError(''); setNotice('') }}>Tarife ekle</button>
          {!available.length && <p>Tarife eklenebilecek etkin katalog kaydı yok.</p>}
        </div>}
    </>}
  </>
}

function TariffForm({ category, price, available, busy, onSave, onCancel }: {
  category: Category
  price?: Price
  available: CatalogItem[]
  busy: boolean
  onSave: (catalogId: number, amount: string, unit: Unit) => void
  onCancel: () => void
}) {
  const [catalogId, setCatalogId] = useState(price?.catalog_id ?? 0)
  const [amount, setAmount] = useState(price?.unit_price == null ? '' : String(price.unit_price))
  const [unit, setUnit] = useState<Unit>(price?.pricing_unit ?? (category === 'carpets' ? 'per_sqm' : category === 'stains' ? 'per_stain' : 'fixed'))
  const [error, setError] = useState('')

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const normalized = normalizePrice(amount)
    if (normalized === null) {
      setError('En fazla iki ondalıklı, sıfır veya pozitif bir tutar girin.')
      return
    }
    if (catalogId) onSave(catalogId, normalized, unit)
  }

  return <form onSubmit={submit}>
    <fieldset className="pricing-fields demo-form" disabled={busy}>
      <legend>{price ? `${price.name} tarifesini düzenle` : 'Yeni tarife'}</legend>
      {!price && <label>Katalog kaydı
        <select required value={catalogId || ''} onChange={event => setCatalogId(Number(event.target.value))}>
          <option value="">Kayıt seçin</option>
          {available.map(item => <option value={item.id} key={item.id}>{item.name}</option>)}
        </select></label>}
      <label>Birim fiyatı (₺)
        <input inputMode="decimal" required value={amount}
          onChange={event => { setAmount(event.target.value); setError('') }} />
      </label>
      {category !== 'carpets' && <label>Fiyat birimi
        <select value={unit} onChange={event => setUnit(event.target.value as Unit)}>
          {Object.entries(units).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select></label>}
      <button type="submit" disabled={price?.unit_price != null && normalizePrice(amount) !== null
        && Number(normalizePrice(amount)) === price.unit_price && unit === price.pricing_unit}>Tarifeyi kaydet</button>
      <button className="secondary" type="button" onClick={onCancel}>Vazgeç</button>
    </fieldset>
    {error && <p role="alert">{error}</p>}
  </form>
}
