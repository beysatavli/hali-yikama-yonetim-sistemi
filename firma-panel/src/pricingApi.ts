import { API_URL } from './api'
export { API_URL } from './api'
export type Kategori = 'Halı Türleri' | 'Leke Çıkarma' | 'Ek Hizmetler' | 'Servis Ücretleri'
export type FiyatBirimi = 'm²' | 'Adet' | 'Leke' | 'Sabit'
export type Katalog = { id: number; name: string }
export type Firma = { id: number; company_name: string; minimum_order_amount: number }
export type Hizmet = {
  id: number; katalogId: number; ad: string; fiyat: number | null; birim: FiyatBirimi; aktif: boolean
  pickup_fee?: number; delivery_fee?: number; return_fee?: number
}
export const kategoriler: Kategori[] = ['Halı Türleri', 'Leke Çıkarma', 'Ek Hizmetler', 'Servis Ücretleri']
const kinds = { 'Halı Türleri': 'carpets', 'Leke Çıkarma': 'stains', 'Ek Hizmetler': 'extras' }
const units: Record<FiyatBirimi, string> = { 'm²': 'per_sqm', Adet: 'per_carpet', Leke: 'per_stain', Sabit: 'fixed' }
const labels: Record<string, FiyatBirimi> = { per_sqm: 'm²', per_carpet: 'Adet', per_stain: 'Leke', fixed: 'Sabit' }

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export async function api<T>(path: string, token: string, method = 'GET', body?: unknown, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    method, signal,
    headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}) },
    ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
  })
  if (!response.ok) {
    let message = response.status === 409 ? 'İşlem güncel kayıtlarla çakışıyor. Verileri yenileyip tekrar deneyin.'
      : response.status === 503 ? 'Hizmet geçici olarak kullanılamıyor. Bir süre sonra tekrar deneyin.'
      : `İşlem tamamlanamadı (${response.status}).`
    try {
      const error = await response.json()
      if (typeof error.detail === 'string') message = error.detail
      else if (Array.isArray(error.detail)) message = 'Girilen alanları ve değerleri kontrol edin.'
    } catch { /* Boş/JSON olmayan hata yanıtı */ }
    if (response.status === 401) message = 'Oturumunuz sona erdi. Çıkış yapıp yeniden giriş yapın.'
    throw new ApiError(response.status, message)
  }
  return response.status === 204 ? undefined as T : response.json()
}

function path(vendorId: number, category: Exclude<Kategori, 'Servis Ücretleri'>) {
  return `/api/vendor-pricing/${vendorId}/${kinds[category]}`
}
type PriceRow = { id: number; catalog_id: number; name: string; unit_price: number | null; pricing_unit: string; is_active: boolean }
type Area = { id: number; district_id: number; district_name: string; city_name: string; is_active: boolean; pickup_fee: number; delivery_fee: number; return_fee: number }
const areaPath = '/api/vendor-service-areas'
async function listAreas(vendorId: number, token: string) {
  const areas: Area[] = []
  for (let offset = 0; ; offset += 100) {
    const page = await api<Area[]>(`${areaPath}/vendor/${vendorId}?offset=${offset}&limit=100`, token)
    areas.push(...page)
    if (page.length < 100) return areas
  }
}
export async function loadCategory(token: string, vendorId: number, category: Kategori): Promise<{catalog: Katalog[]; rows: Hizmet[]}> {
  if (category === 'Servis Ücretleri') {
    const [catalog, areas] = await Promise.all([
      api<Katalog[]>(`${areaPath}/vendor/${vendorId}/districts`, token), listAreas(vendorId, token),
    ])
    return { catalog, rows: areas.map(area => ({
      ...area, katalogId: area.district_id, ad: `${area.city_name} / ${area.district_name}`, aktif: area.is_active,
      fiyat: null, birim: 'Sabit',
    })) }
  }
  const data = await api<{ catalog: Katalog[]; prices: PriceRow[] }>(path(vendorId, category), token)
  return { catalog: data.catalog, rows: data.prices.map(row => ({
    id: row.id, katalogId: row.catalog_id, ad: row.name, aktif: row.is_active,
    fiyat: row.unit_price, birim: labels[row.pricing_unit],
  })) }
}
export type FiyatFormu = { katalogId: number; fiyat: number; birim: FiyatBirimi; pickup_fee: number; delivery_fee: number; return_fee: number }
export function savePrice(token: string, vendorId: number, category: Kategori, id: number | null, form: FiyatFormu) {
  if (category === 'Servis Ücretleri') {
    const body = { pickup_fee: form.pickup_fee, delivery_fee: form.delivery_fee, return_fee: form.return_fee }
    return id === null
      ? api(`${areaPath}/vendor/${vendorId}/district/${form.katalogId}`, token, 'PUT', body)
      : api(`${areaPath}/${id}`, token, 'PATCH', body)
  }
  const body = { unit_price: form.fiyat, pricing_unit: category === 'Halı Türleri' ? 'per_sqm' : units[form.birim] }
  return id === null ? api(path(vendorId, category), token, 'POST', { ...body, catalog_id: form.katalogId })
    : api(`${path(vendorId, category)}/${id}`, token, 'PATCH', body)
}
const recordPath = (vendorId: number, category: Kategori, id: number) =>
  category === 'Servis Ücretleri' ? `${areaPath}/${id}` : `${path(vendorId, category)}/${id}`
export function setPriceStatus(token: string, vendorId: number, category: Kategori, id: number, active: boolean) {
  return api(recordPath(vendorId, category, id), token, 'PATCH', { is_active: active })
}
export function deletePrice(token: string, vendorId: number, category: Kategori, id: number) {
  return api(recordPath(vendorId, category, id), token, 'DELETE')
}
export function saveMinimum(token: string, vendorId: number, amount: number) {
  return api<Firma>(`/api/vendors/${vendorId}/minimum-order`, token, 'PATCH', { minimum_order_amount: amount })
}
