export const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')
export type User = { id: number; full_name: string; phone_number: string; email: string | null; roles: string[] }
export type Session = { token: string; user: User }
export type Vendor = { id: number; company_name: string; roles: string[] }
export type Address = { recipient_name: string; recipient_phone: string; city_name: string; district_name: string; neighborhood: string; address_line: string }
export type OrderItem = { id: number; declared_name: string; declared_carpet_type_id: number | null; declared_length_m: number | null; declared_width_m: number | null; declared_sqm: number | null; declared_has_stains: boolean | null; declared_condition_description: string | null; customer_note: string | null }
export type Order = { id: number; order_number: string; status: string; items: OrderItem[]; addresses: Address[] }
export type CarpetType = { id: number; name: string }
export type Inspection = { id: number; order_item_id: number; version_number: number; carpet_type_id: number; length_m: number; width_m: number; sqm: number; has_stains: boolean; condition_description: string | null; inspection_note: string | null; inspected_at: string; inspected_by: number }
export type QuoteItem = { id: number; line_type: string; description: string; pricing_unit: string; quantity: number; unit_price: number; line_total: number; order_item_id: number | null; inspection_id: number | null; carpet_type_name: string | null; length_m: number | null; width_m: number | null }
export type Quote = { id: number; version_number: number; quote_type: string; status: string; previous_quote_id: number | null; revision_reason: string | null; note: string | null; expires_at: string | null; items: QuoteItem[]; total_amount: number; decision: { decision: string; reason: string | null; total_amount: number; decided_at: string } | null }
export type ExtraServicePrice = { price_id: number; extra_service_id: number; name: string; pricing_unit: string; unit_price: number; is_active: boolean }
export type Appointment = { id: number; order_id: number; time_slot_id: number; appointment_type: string; proposal_source: string; status: string }
export type Slot = { id: number; starts_at: string; ends_at: string; slot_type: string; remaining_capacity: number }
export type Staff = { id: number; user_id: number; full_name: string; is_active: boolean; left_at: string | null; roles: { id: number; role_code: string; revoked_at: string | null }[] }
export type Vehicle = { id: number; license_plate: string; model: string | null; capacity_sqm: string | null; status: string }
export type Task = { id: number; appointment_id: number; staff_id: number; vehicle_id: number; status: string }
export type Context = { order_id: number; order_status: string; appointment_type: string; starts_at: string; address: Address; can_record_return: boolean; can_record_delivery: boolean }
export type Options = { staff: { staff_id: number; full_name: string }[]; vehicles: { vehicle_id: number; license_plate: string }[] }
export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) { super(message); this.status = status }
}
export async function request<T>(path: string, token?: string, method = 'GET', body?: unknown): Promise<T> {
  let response: Response
  const form = body instanceof FormData
  try {
    response = await fetch(`${API_URL}${path}`, { method,
      headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(body !== undefined && !form ? { 'Content-Type': 'application/json' } : {}) },
      body: form ? body : body !== undefined ? JSON.stringify(body) : undefined })
  } catch { throw new ApiError('Sunucuya ulaşılamadı. Demo servislerini kontrol edip tekrar deneyin.', 0) }
  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = Array.isArray(data.detail) ? data.detail.map((item: { msg: string }) => item.msg).join(' · ') : data.detail
    throw new ApiError(detail || `İşlem tamamlanamadı (${response.status}).`, response.status)
  }
  return data as T
}
export async function vendorScopes(session: Session): Promise<Vendor[]> {
  const memberships = await request<(Staff & { vendor_id: number })[]>('/api/vendor-staff/me', session.token)
  const scopes = new Map<number, string[]>()
  for (const item of memberships) if (item.is_active && !item.left_at) scopes.set(item.vendor_id, item.roles.filter(role => !role.revoked_at).map(role => role.role_code))
  if (session.user.roles.includes('vendor_owner')) {
    try { const own = await request<{ id: number }>('/api/vendors/me', session.token); scopes.set(own.id, [...(scopes.get(own.id) || []), 'vendor_owner']) }
    catch (error) { if (!(error instanceof ApiError) || error.status !== 404) throw error }
  }
  const vendors = await request<{ id: number; company_name: string }[]>('/api/vendors/')
  return vendors.filter(vendor => scopes.has(vendor.id)).map(vendor => ({ ...vendor, roles: scopes.get(vendor.id)! }))
}
const labels: Record<string, string> = {
  pending: 'Talep alındı', pickup_scheduled: 'Alım planlandı', picked_up: 'Halılar teslim alındı', at_facility: 'Tesise ulaştı',
  under_inspection: 'Fiziksel kontrolde', awaiting_price_approval: 'Fiyat onayı bekleniyor', awaiting_payment: 'Ödeme bekleniyor', price_rejected: 'Fiyat reddedildi',
  return_scheduled: 'Geri teslim planlandı', returning: 'Geri teslim sürüyor', returned: 'Geri teslim edildi',
  ready_for_delivery: 'Teslimata hazır', out_for_delivery: 'Dağıtımda', delivered: 'Teslim edildi',
  draft: 'Taslak', sent: 'Gönderildi', withdrawn: 'Geri çekildi', accepted: 'Kabul edildi', final: 'Kesin teklif', estimate: 'Ön fiyat',
  requested: 'Onay bekliyor', confirmed: 'Onaylandı', rejected: 'Reddedildi', cancelled: 'İptal edildi',
  assigned: 'Atandı', in_progress: 'Başladı', completed: 'Tamamlandı',
  active: 'Aktif', inactive: 'Pasif', maintenance: 'Bakımda', pickup: 'Alım', delivery: 'Teslimat', return: 'Geri teslimat',
  vendor_owner: 'Firma sahibi', vendor_manager: 'Firma yöneticisi', operations_staff: 'Operasyon', courier: 'Kurye', quality_control: 'Kalite kontrol',
}
export const label = (value: string) => labels[value] || value
export const dateLabel = (value: string) => new Date(value).toLocaleString('tr-TR', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })
