import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import AracTeslimatYonetimi from '../src/AracTeslimatYonetimi'
import RandevuYonetimi from '../src/RandevuYonetimi'

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
const starts = '2099-11-25T10:00:00.000Z'
const ends = '2099-11-25T12:00:00.000Z'
const slot = { id: 32, slot_type: 'pickup', starts_at: starts, ends_at: ends,
  max_appointments: 3, remaining_capacity: 2, is_active: true }
const appointment = { id: 8, order_id: 21, time_slot_id: 32, appointment_type: 'pickup',
  proposal_source: 'customer', status: 'requested', notes: null }
const order = { id: 21, order_number: 'SIP-OPERASYON', status: 'pending' }
const vehicle = { id: 14, license_plate: '34DEMO01', brand: 'Demo', model: 'Servis',
  capacity_sqm: null, status: 'active', deleted_at: null }

function requestParts(url: string, options: RequestInit) {
  expect((options.headers as Record<string, string>).Authorization).toBe('Bearer vendor-test')
  return [new URL(url).pathname, options.method, options.body ? JSON.parse(String(options.body)) : null] as const
}

afterEach(() => vi.unstubAllGlobals())

it('randevuyu sunucuda onaylar ve alım planını ayrı işlemle kaydeder', async () => {
  let status = 'requested'
  let planned = false
  let rejectOnce = true
  vi.stubGlobal('fetch', vi.fn((url: string, options: RequestInit) => {
    const [path, method, body] = requestParts(url, options)
    if (path === '/api/appointments/vendor/7') return json([{ ...appointment, status },
      { ...appointment, id: 9, order_id: 22, proposal_source: 'vendor' }])
    if (path === '/api/vendor-time-slots/vendor/7') return json([slot])
    if (path === '/api/orders/vendor/7') return json([{ ...order, status: planned ? 'pickup_scheduled' : 'pending' }])
    if (path === '/api/appointments/8/status') {
      expect(method).toBe('PATCH')
      expect(body).toEqual({ status: 'confirmed' })
      if (rejectOnce) return json({ detail: 'Randevu saati doldu.' }, 409)
      status = 'confirmed'
      return json({ ...appointment, status })
    }
    if (path === '/api/orders/21/status') {
      expect(method).toBe('PATCH')
      expect(new URL(url).searchParams.get('new_status')).toBe('pickup_scheduled')
      planned = true
      return json({ ...order, status: 'pickup_scheduled' })
    }
    throw new Error(path)
  }))

  render(<RandevuYonetimi token="vendor-test" vendorId={7} canPlanPickup />)
  const customer = await screen.findByRole('row', { name: /SIP-OPERASYON/ })
  const own = screen.getByRole('row', { name: /Sipariş #22/ })
  expect(within(own).queryByRole('button', { name: 'Onayla' })).toBeNull()
  fireEvent.click(within(customer).getByRole('button', { name: 'Onayla' }))
  expect((await screen.findByRole('alert')).textContent).toContain('Randevu saati doldu')
  expect(within(customer).getByText('Onay bekliyor')).toBeTruthy()
  rejectOnce = false
  fireEvent.click(within(customer).getByRole('button', { name: 'Onayla' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Alımı Planla' }))
  await screen.findByText(/Alım planlandı/)
  await waitFor(() => expect(screen.queryByRole('button', { name: 'Alımı Planla' })).toBeNull())
})

it('firma için saat aralığı açar ve kalan kapasiteyi sunucudan gösterir', async () => {
  let created = false
  vi.stubGlobal('fetch', vi.fn((url: string, options: RequestInit) => {
    const [path, method, body] = requestParts(url, options)
    if (method === 'POST' && path === '/api/vendor-time-slots/vendor/7') {
      expect(body).toEqual({ slot_type: 'return', starts_at: new Date('2099-11-25T10:00').toISOString(),
        ends_at: new Date('2099-11-25T12:00').toISOString(), max_appointments: 3 })
      created = true
      return json({ ...slot, slot_type: 'return' }, 201)
    }
    if (path === '/api/vendor-time-slots/vendor/7') return json(created ? [{ ...slot, slot_type: 'return' }] : [])
    return json([])
  }))
  render(<RandevuYonetimi token="vendor-test" vendorId={7} canPlanPickup />)
  fireEvent.click(screen.getByRole('button', { name: 'Saat Aralıkları' }))
  fireEvent.click(screen.getByRole('button', { name: 'Saat Aralığı Aç' }))
  fireEvent.change(screen.getByLabelText('Randevu türü', { exact: true }), { target: { value: 'return' } })
  fireEvent.change(screen.getByLabelText('Başlangıç (yerel saat)'), { target: { value: '2099-11-25T10:00' } })
  fireEvent.change(screen.getByLabelText('Bitiş (yerel saat)'), { target: { value: '2099-11-25T12:00' } })
  fireEvent.change(screen.getByLabelText('Kapasite'), { target: { value: '3' } })
  fireEvent.click(screen.getByRole('button', { name: 'Saat Aralığını Kaydet' }))
  expect(within(await screen.findByRole('row', { name: /Geri teslim #32/ })).getByText('2 / 3')).toBeTruthy()
})

it('araç kaydeder ve yalnızca onaylı planlanmış alıma aktif kaynakları atar', async () => {
  const vehicles = [vehicle]
  let taskCreated = false
  let rejectFirst = true
  vi.stubGlobal('fetch', vi.fn((url: string, options: RequestInit) => {
    const [path, method, body] = requestParts(url, options)
    if (method === 'POST' && path === '/api/vehicles/vendor/7') {
      expect(body.license_plate).toBe('34DEMO02')
      vehicles.push({ ...vehicle, id: 15, ...body })
      return json(vehicles[1], 201)
    }
    if (path === '/api/vehicles/vendor/7') return json(vehicles)
    if (path === '/api/appointments/vendor/7') return json([
      { ...appointment, status: 'confirmed' }, { ...appointment, id: 9, order_id: 22 },
    ])
    if (path === '/api/vendor-time-slots/vendor/7') return json([slot])
    if (path === '/api/orders/vendor/7') return json([{ ...order, status: 'pickup_scheduled' },
      { id: 22, order_number: 'SIP-BEKLEYEN', status: 'pending' }])
    if (path.endsWith('/assignment-options')) return json({ staff: [{ staff_id: 17, full_name: 'Demo Kurye' }],
      vehicles: vehicles.map((item) => ({ vehicle_id: item.id, license_plate: item.license_plate })) })
    if (path === '/api/transport-tasks/') {
      expect(body).toEqual({ appointment_id: 8, staff_id: 17, vehicle_id: 15, notes: null })
      if (rejectFirst) return json({ detail: 'Araç bu saatte başka görevde.' }, 409)
      taskCreated = true
      return json({ id: 42 }, 201)
    }
    if (path === '/api/transport-tasks/vendor/7') return json(taskCreated ?
      [{ id: 42, appointment_id: 8, staff_id: 17, vehicle_id: 15, status: 'assigned' }] : [])
    throw new Error(path)
  }))

  render(<AracTeslimatYonetimi token="vendor-test" vendorId={7} />)
  await screen.findByRole('row', { name: /34DEMO01/ })
  fireEvent.click(screen.getByRole('button', { name: 'Yeni Araç' }))
  fireEvent.change(screen.getByLabelText('Plaka'), { target: { value: '34 demo 02' } })
  fireEvent.click(screen.getByRole('button', { name: 'Aracı Kaydet' }))
  await screen.findByRole('row', { name: /34DEMO02/ })
  fireEvent.click(screen.getByRole('button', { name: 'Taşıma Görevleri' }))
  const subject = await screen.findByRole('button', { name: 'Görev Ata' }) as HTMLButtonElement
  await waitFor(() => expect(subject.disabled).toBe(false))
  fireEvent.click(subject)
  expect(screen.queryByRole('option', { name: /SIP-BEKLEYEN/ })).toBeNull()
  fireEvent.change(screen.getByLabelText('Onaylı randevu'), { target: { value: '8' } })
  fireEvent.change(screen.getByLabelText('Kurye'), { target: { value: '17' } })
  fireEvent.change(screen.getByLabelText('Araç'), { target: { value: '15' } })
  fireEvent.click(screen.getByRole('button', { name: 'Atamayı Kaydet' }))
  expect((await screen.findByRole('alert')).textContent).toContain('başka görevde')
  rejectFirst = false
  fireEvent.click(screen.getByRole('button', { name: 'Atamayı Kaydet' }))
  expect(within(await screen.findByRole('row', { name: /#42/ })).getByText('Atandı')).toBeTruthy()
})
