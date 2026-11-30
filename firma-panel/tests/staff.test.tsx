import { fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import PersonelYonetimi from '../src/PersonelYonetimi'

const joined = '2026-11-25T12:00:00+03:00'
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
const assignment = (id: number, role_code: string) => ({ id, role_code, assigned_at: joined, revoked_at: null as string | null })
const member = { id: 12, user_id: 4, full_name: 'Demo Personel', joined_at: joined, is_active: true, left_at: null, roles: [assignment(11, 'operations_staff')] }

afterEach(() => vi.unstubAllGlobals())

it('mevcut hesabı firmaya ekler, görev ve aktiflik değişikliklerini yeniden okur', async () => {
  let staff: typeof member | undefined
  const fetch = vi.fn((url: string, options: RequestInit) => {
    const path = new URL(url).pathname
    expect(options.headers).toMatchObject({ Authorization: 'Bearer firm' })
    if (path === '/api/vendor-staff/vendor/7') {
      if (options.method === 'GET') return json(staff ? [staff] : [])
      expect(options.method).toBe('POST')
      expect(JSON.parse(String(options.body))).toEqual({ user_id: 4, roles: ['operations_staff'] })
      staff = { ...member, roles: [assignment(11, 'operations_staff')] }
      return json(staff, 201)
    }
    if (!staff) throw new Error('Personel eklenmedi.')
    if (path === '/api/vendor-staff/12/roles') {
      expect(options.method).toBe('POST')
      expect(JSON.parse(String(options.body))).toEqual({ role_code: 'quality_control' })
      const role = assignment(13, 'quality_control')
      staff = { ...staff, roles: [...staff.roles, role] }
      return json(role, 201)
    }
    if (path === '/api/vendor-staff/12/roles/13/revoke') {
      expect(options.method).toBe('PATCH')
      expect(options.body).toBeUndefined()
      const role = { ...staff.roles[1], revoked_at: joined }
      staff = { ...staff, roles: [staff.roles[0], role] }
      return json(role)
    }
    if (path === '/api/vendor-staff/12/status') {
      expect(options.method).toBe('PATCH')
      const { status } = JSON.parse(String(options.body))
      staff = { ...staff, is_active: status === 'active' }
      return json(staff)
    }
    throw new Error(path)
  })
  vi.stubGlobal('fetch', fetch)
  render(<PersonelYonetimi token="firm" vendorId={7} actorId={2} ownerUserId={2} />)

  fireEvent.click(await screen.findByRole('button', { name: 'Yeni personel' }))
  fireEvent.change(screen.getByLabelText('Kullanıcı numarası'), { target: { value: '4' } })
  fireEvent.click(screen.getByLabelText('Operasyon personeli'))
  fireEvent.click(screen.getByRole('button', { name: 'Personeli ekle' }))
  await screen.findByText('Personel üyeliği kaydedildi.')
  fireEvent.change(await screen.findByLabelText('Yeni görev'), { target: { value: 'quality_control' } })
  fireEvent.click(screen.getByRole('button', { name: 'Görev ata' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Kalite kontrol görevini kaldır' }))
  await screen.findByText(/Kalite kontrol · Atandı.*Kaldırıldı/)
  fireEvent.click(screen.getByRole('button', { name: 'Pasifleştir' }))
  await screen.findByRole('cell', { name: 'Pasif' })
  fireEvent.click(await screen.findByRole('button', { name: 'Etkinleştir' }))
  await screen.findByRole('cell', { name: 'Aktif' })
  expect(fetch.mock.calls.filter(([, options]) => options.method === 'PATCH')).toHaveLength(3)
})

it('yöneticiye yönetici atamayı ve kendi üyeliğini değiştirmeyi göstermez', async () => {
  const manager = { ...member, roles: [assignment(20, 'vendor_manager')] }
  vi.stubGlobal('fetch', vi.fn().mockImplementation(() => json([manager])))
  render(<PersonelYonetimi token="firm" vendorId={7} actorId={4} ownerUserId={2} />)
  fireEvent.click(await screen.findByRole('button', { name: 'Demo Personel ayrıntısı' }))
  const details = within(screen.getByRole('region', { name: 'Personel ayrıntısı' }))
  expect(details.getByText(/Firma yöneticisi · Atandı/)).toBeTruthy()
  expect(details.queryByRole('button', { name: 'Pasifleştir' })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Yeni personel' }))
  expect(screen.queryByLabelText('Firma yöneticisi')).toBeNull()
})

it('açık taşıma görevi nedeniyle reddedilen durum değişikliğini yansıtır', async () => {
  vi.stubGlobal('fetch', vi.fn((_url: string, options: RequestInit) =>
    options.method === 'GET' ? json([member]) : json({ detail: 'Personelin açık taşıma görevi var.' }, 409)))
  render(<PersonelYonetimi token="firm" vendorId={7} actorId={2} ownerUserId={2} />)
  fireEvent.click(await screen.findByRole('button', { name: 'Demo Personel ayrıntısı' }))
  fireEvent.click(screen.getByRole('button', { name: 'Pasifleştir' }))
  expect((await screen.findByRole('alert')).textContent).toContain('açık taşıma görevi var')
  expect(screen.getByRole('cell', { name: 'Aktif' })).toBeTruthy()
  expect(screen.queryByRole('cell', { name: 'Pasif' })).toBeNull()
})
