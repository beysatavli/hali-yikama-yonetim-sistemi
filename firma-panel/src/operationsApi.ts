import { useEffect, useState } from 'react'
import { api } from './pricingApi'

export type AppointmentType = 'pickup' | 'delivery' | 'return'
export type AppointmentStatus = 'requested' | 'confirmed' | 'completed' | 'cancelled' | 'rejected'
export type DispatchOrder = { id: number; order_number: string; status: string }
export type Appointment = {
  id: number; order_id: number; time_slot_id: number; appointment_type: AppointmentType
  proposal_source: 'customer' | 'vendor'; status: AppointmentStatus; notes: string | null
}
export type TimeSlot = {
  id: number; slot_type: AppointmentType; starts_at: string; ends_at: string; is_active: boolean
  max_appointments: number; remaining_capacity: number
}
export type VehicleStatus = 'active' | 'maintenance' | 'inactive'
export type Vehicle = {
  id: number; license_plate: string; brand: string | null; model: string | null; capacity_sqm: string | null
  status: VehicleStatus; deleted_at: string | null
}
export type TransportTask = {
  id: number; appointment_id: number; staff_id: number; vehicle_id: number; status: 'assigned' | 'in_progress' | 'completed' | 'cancelled'
  assigned_at: string; notes: string | null
}
export type AssignmentOptions = {
  staff: { staff_id: number; full_name: string }[]
  vehicles: { vehicle_id: number; license_plate: string }[]
}

export const appointmentTypeLabels: Record<AppointmentType, string> = { pickup: 'Alım', delivery: 'Teslimat', return: 'Geri teslim' }
export const appointmentStatusLabels: Record<AppointmentStatus, string> = {
  requested: 'Onay bekliyor', confirmed: 'Onaylandı', completed: 'Tamamlandı', cancelled: 'İptal edildi', rejected: 'Reddedildi',
}
export const vehicleStatusLabels: Record<VehicleStatus, string> = { active: 'Aktif', maintenance: 'Bakımda', inactive: 'Pasif' }
export const taskStatusLabels: Record<TransportTask['status'], string> = {
  assigned: 'Atandı', in_progress: 'Devam ediyor', completed: 'Tamamlandı', cancelled: 'İptal edildi',
}

export function errorMessage(error: unknown) {
  return error instanceof Error ? error.message : 'İşlem tamamlanamadı.'
}

export function slotLabel(slot: TimeSlot) {
  const render = (value: string) => new Date(value).toLocaleString('tr-TR', { dateStyle: 'short', timeStyle: 'short' })
  return render(slot.starts_at) + ' – ' + render(slot.ends_at)
}

export function orderLabel(order: DispatchOrder | undefined, id: number) {
  return order?.order_number || 'Sipariş #' + id
}

export const appointmentsPath = (vendorId: number) => '/api/appointments/vendor/' + vendorId
export const slotsPath = (vendorId: number) => '/api/vendor-time-slots/vendor/' + vendorId
export const vehiclesPath = (vendorId: number) => '/api/vehicles/vendor/' + vendorId
export const tasksPath = (vendorId: number) => '/api/transport-tasks/vendor/' + vendorId

export async function readPages<T>(path: string, token: string, include: (item: T) => boolean = () => true) {
  const items: T[] = []
  const limit = 100
  const separator = path.includes('?') ? '&' : '?'
  for (let offset = 0; ; offset += limit) {
    const page = await api<T[]>(path + separator + 'offset=' + offset + '&limit=' + limit, token)
    items.push(...page.filter(include))
    if (page.length < limit) return items
  }
}

export function loadAppointments(vendorId: number, token: string) {
  return Promise.all([
    readPages<Appointment>(appointmentsPath(vendorId), token),
    readPages<TimeSlot>(slotsPath(vendorId) + '?include_unavailable=true', token),
    api<DispatchOrder[]>('/api/orders/vendor/' + vendorId, token),
  ]).then(([appointments, slots, orders]) => ({ appointments, slots, orders }))
}

export function useOperationsData<T>(load: () => Promise<T>) {
  const [revision, setRevision] = useState(0)
  const [result, setResult] = useState<{ load: typeof load; revision: number; data?: T; error?: string }>()
  useEffect(() => {
    let active = true
    load().then(
      (data) => { if (active) setResult({ load, revision, data }) },
      (failure: unknown) => { if (active) setResult({ load, revision, error: errorMessage(failure) }) },
    )
    return () => { active = false }
  }, [load, revision])
  const current = result?.load === load && result.revision === revision ? result : undefined
  return { data: current?.data, error: current?.error, loading: !current, reload: () => setRevision((value) => value + 1) }
}

export function useOperation(reload: () => void) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  function reset() {
    setError('')
    setMessage('')
  }

  async function run(action: () => Promise<unknown>, success: string, close?: () => void) {
    if (busy) return
    setBusy(true)
    reset()
    try {
      await action()
      close?.()
      setMessage(success)
      reload()
    } catch (failure) {
      setError(errorMessage(failure))
    } finally {
      setBusy(false)
    }
  }

  return { busy, error, message, reset, run }
}

const appointmentStages: Record<AppointmentType, string[]> = {
  pickup: ['pending', 'pickup_scheduled'], delivery: ['ready_for_delivery'], return: ['price_rejected', 'return_scheduled'],
}

export function canPropose(order: DispatchOrder, type: AppointmentType, appointments: Appointment[]) {
  return appointmentStages[type].includes(order.status) &&
    !appointments.some((item) => item.order_id === order.id && item.appointment_type === type &&
      ['requested', 'confirmed', 'completed'].includes(item.status))
}

export function slotHasSpace(slot: TimeSlot) {
  return slot.is_active && slot.remaining_capacity > 0 && new Date(slot.starts_at).getTime() > Date.now()
}
