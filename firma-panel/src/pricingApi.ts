import { API_URL } from './api'
export { API_URL } from './api'
export type Kategori = 'Halı Türleri' | 'Leke Çıkarma' | 'Ek Hizmetler' | 'Servis Ücretleri'
export type FiyatBirimi = 'm²' | 'Adet' | 'Leke' | 'Sabit'
export type Katalog = { id: number; name: string }
export type Firma = { id: number; company_name: string; minimum_order_amount: number }
export type Hizmet = {
  id: number; katalogId: number; ad: string; fiyat: number; birim: FiyatBirimi; aktif: boolean
  pickup_fee?: number; delivery_fee?: number; return_fee?: number
}
export const kategoriler: Kategori[] = ['Halı Türleri', 'Leke Çıkarma', 'Ek Hizmetler', 'Servis Ücretleri']
const kinds = { 'Halı Türleri': 'carpets', 'Leke Çıkarma': 'stains', 'Ek Hizmetler': 'extras', 'Servis Ücretleri': 'areas' }
const units: Record<FiyatBirimi, string> = { 'm²': 'per_sqm', Adet: 'per_carpet', Leke: 'per_stain', Sabit: 'fixed' }
const labels: Record<string, FiyatBirimi> = { per_sqm: 'm²', per_carpet: 'Adet', per_stain: 'Leke', fixed: 'Sabit' }

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export async function api<T>(path: string, token: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    method,
    headers: { Authorization: `Bearer ${token}`, ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}) },
    ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
  })
  if (!response.ok) {
    let message = `İşlem tamamlanamadı (${response.status}).`
    try {
      const error = await response.json()
      if (typeof error.detail === 'string') message = error.detail
      else if (Array.isArray(error.detail)) message = 'Alanları kontrol edin: geçerli, negatif olmayan ve en fazla iki ondalıklı tutarlar girin.'
    } catch { /* Boş/JSON olmayan hata yanıtı */ }
    if (response.status === 401) message = 'Oturumunuz sona erdi. Çıkış yapıp yeniden giriş yapın.'
    throw new ApiError(response.status, message)
  }
  return response.status === 204 ? undefined as T : response.json()
}

function path(vendorId: number, category: Kategori) {
  return `/api/vendor-pricing/${vendorId}/${kinds[category]}`
}
type PriceRow = {
  id: number; catalog_id: number; name: string; unit_price?: number; pricing_unit?: string; is_active: boolean
  pickup_fee?: number; delivery_fee?: number; return_fee?: number
}
function convert(row: PriceRow): Hizmet {
  return { id: row.id, katalogId: row.catalog_id, ad: row.name, aktif: row.is_active,
    fiyat: row.unit_price ?? ((row.pickup_fee ?? 0) + (row.delivery_fee ?? 0)),
    birim: labels[row.pricing_unit ?? 'fixed'],
    pickup_fee: row.pickup_fee, delivery_fee: row.delivery_fee, return_fee: row.return_fee }
}
export async function loadCategory(token: string, vendorId: number, category: Kategori) {
  if (category === 'Halı Türleri') {
    const [catalog, rows] = await Promise.all([
      api<Katalog[]>('/api/carpet-types/', token),
      api<{ id: number; carpet_type_id: number; price_per_sqm: number; is_active: boolean }[]>(`/api/vendor-services/manage/${vendorId}`, token),
    ])
    return { catalog, rows: rows.map((r): Hizmet => ({ id: r.id, katalogId: r.carpet_type_id,
      ad: catalog.find((c) => c.id === r.carpet_type_id)?.name ?? `Halı Türü #${r.carpet_type_id}`,
      fiyat: r.price_per_sqm, birim: 'm²', aktif: r.is_active })) }
  }
  const [catalog, rows] = await Promise.all([
    api<Katalog[]>(`${path(vendorId, category)}/catalog`, token), api<PriceRow[]>(path(vendorId, category), token),
  ])
  return { catalog, rows: rows.map(convert) }
}
export type FiyatFormu = { katalogId: number; fiyat: number; birim: FiyatBirimi; pickup_fee: number; delivery_fee: number; return_fee: number }
export async function savePrice(token: string, vendorId: number, category: Kategori, id: number | null, form: FiyatFormu) {
  if (category === 'Halı Türleri') {
    if (id !== null) return api(`/api/vendor-services/${id}?price_per_sqm=${form.fiyat}`, token, 'PATCH')
    return api('/api/vendor-services/', token, 'POST', { vendor_id: vendorId, carpet_type_id: form.katalogId, price_per_sqm: form.fiyat })
  }
  const body = category === 'Servis Ücretleri'
    ? { pickup_fee: form.pickup_fee, delivery_fee: form.delivery_fee, return_fee: form.return_fee }
    : { unit_price: form.fiyat, pricing_unit: units[form.birim] }
  return api(path(vendorId, category) + (id === null ? '' : `/${id}`), token, id === null ? 'POST' : 'PATCH',
    { ...body, ...(id === null ? { catalog_id: form.katalogId } : {}) })
}
export function setPriceStatus(token: string, vendorId: number, category: Kategori, id: number, active: boolean) {
  return api(category === 'Halı Türleri' ? `/api/vendor-services/${id}/status` : `${path(vendorId, category)}/${id}`,
    token, 'PATCH', { is_active: active })
}
export function deletePrice(token: string, vendorId: number, category: Kategori, id: number) {
  return api(category === 'Halı Türleri' ? `/api/vendor-services/${id}` : `${path(vendorId, category)}/${id}`, token, 'DELETE')
}
export function saveMinimum(token: string, vendorId: number, amount: number) {
  return api<Firma>(`/api/vendors/${vendorId}/minimum-order`, token, 'PATCH', { minimum_order_amount: amount })
}
