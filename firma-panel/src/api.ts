export const API_URL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')
export type User = { id: number; full_name: string; phone_number: string; email: string | null; roles: string[] }
export type Session = { token: string; user: User }
export type Vendor = { id: number; company_name: string; roles: string[] }
export type Address = { recipient_name: string; recipient_phone: string; city_name: string; district_name: string; neighborhood: string; address_line: string }
export type Order = { id: number; order_number: string; status: string; items: { declared_name: string }[]; addresses: Address[] }
export type Appointment = { id: number; order_id: number; time_slot_id: number; appointment_type: string; proposal_source: string; status: string }
export type Slot = { id: number; starts_at: string; ends_at: string; slot_type: string; remaining_capacity: number }
export type Staff = { id: number; user_id: number; full_name: string; is_active: boolean; left_at: string | null; roles: { id: number; role_code: string; revoked_at: string | null }[] }
export type Vehicle = { id: number; license_plate: string; model: string | null; capacity_sqm: string | null; status: string }
export type Task = { id: number; appointment_id: number; staff_id: number; vehicle_id: number; status: string }
export type Context = { order_id: number; order_status: string; appointment_type: string; starts_at: string; address: Address }
export type Options = { staff: { staff_id: number; full_name: string }[]; vehicles: { vehicle_id: number; license_plate: string }[] }
export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) { super(message); this.status = status }
}
export async function request<T>(path: string, token?: string, method = 'GET', body?: unknown): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, { method,
      headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}) },
      body: body !== undefined ? JSON.stringify(body) : undefined })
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
  requested: 'Onay bekliyor', confirmed: 'Onaylandı', rejected: 'Reddedildi', cancelled: 'İptal edildi',
  assigned: 'Atandı', in_progress: 'Alıma gidiliyor', completed: 'Tamamlandı',
  active: 'Aktif', inactive: 'Pasif', maintenance: 'Bakımda', pickup: 'Alım', delivery: 'Teslimat', return: 'Geri teslimat',
  vendor_owner: 'Firma sahibi', vendor_manager: 'Firma yöneticisi', operations_staff: 'Operasyon', courier: 'Kurye', quality_control: 'Kalite kontrol',
}
export const label = (value: string) => labels[value] || value
export const dateLabel = (value: string) => new Date(value).toLocaleString('tr-TR', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })
