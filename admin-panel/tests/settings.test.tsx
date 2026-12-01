import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import SistemAyarlari from '../src/SistemAyarlari'
import FirmaYonetimi from '../src/FirmaYonetimi'
import KullaniciYonetimi from '../src/KullaniciYonetimi'

afterEach(() => vi.unstubAllGlobals())

it('ayarlar gerçek firma tutarlarını ve rol listesini salt okunur gösterir', async () => {
  const fetch = vi.fn(async (url: string, options: RequestInit) => {
    expect(options.method).toBe('GET')
    expect(options.headers).toMatchObject({ Authorization: 'Bearer admin' })
    const data = url.includes('/api/admin/users')
      ? { role_options: [{ code: 'quality_control', name: 'Kalite Kontrol' }] }
      : [{ id: 12, company_name: 'Kayıtlı Firma', commission_rate: 7.25, minimum_order_amount: 325.5 }]
    return new Response(JSON.stringify(data))
  })
  vi.stubGlobal('fetch', fetch)
  render(<SistemAyarlari token="admin" />)
  const row = await screen.findByRole('row', { name: /Kayıtlı Firma/ })
  expect(within(row).getByText(/7,25/)).toBeTruthy()
  expect(within(row).getByText(/325,50/)).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Rol ve Yetkiler' }))
  expect(await screen.findByText('quality_control')).toBeTruthy()
  expect(fetch).toHaveBeenCalledTimes(2)
})

const json = (data: unknown, status = 200) => new Response(status === 204 ? null : JSON.stringify(data), { status })

it('platform ayarlarını okur ve yalnızca değişen alanları gönderir', async () => {
  const initial = { platform_name: 'Halı Yıkama', support_email: 'demo@example.com', support_phone: '', maintenance_mode: false, minimum_order_amount: '50.00' }
  const fetch = vi.fn(async (_url: string, options: RequestInit) => options.method === 'PATCH'
    ? json({ ...initial, maintenance_mode: true, minimum_order_amount: '120.50' }) : json(initial))
  vi.stubGlobal('fetch', fetch)
  render(<SistemAyarlari token="admin" />)
  fireEvent.click(screen.getByRole('button', { name: 'Platform Ayarları' }))
  expect((await screen.findByLabelText<HTMLInputElement>('Platform adı')).value).toBe(initial.platform_name)
  fireEvent.click(screen.getByRole('checkbox', { name: 'Bakım modu' }))
  fireEvent.change(screen.getByLabelText('Platform minimum sipariş tutarı (TL)'), { target: { value: '120,50' } })
  fireEvent.click(screen.getByRole('button', { name: 'Platform Ayarlarını Kaydet' }))
  await screen.findByText('Platform ayarları kaydedildi.')
  expect(fetch.mock.calls.find(([, options]) => options.method === 'PATCH')?.[0]).toMatch(/\/api\/admin\/system-parameters\/effective\/platform$/)
  expect(JSON.parse(String(fetch.mock.calls.find(([, options]) => options.method === 'PATCH')?.[1].body)))
    .toEqual({ maintenance_mode: true, minimum_order_amount: '120.50' })
  expect((screen.getByRole<HTMLButtonElement>('button', { name: 'Platform Ayarlarını Kaydet' })).disabled).toBe(true)
})

it('firma komisyonunu API yanıtıyla günceller', async () => {
  const fetch = vi.fn(async (_url: string, options: RequestInit) => options.method === 'PATCH'
    ? json({ vendor_id: 12, commission_rate: '9.50' })
    : json([{ id: 12, company_name: 'Kayıtlı Firma', commission_rate: 7, minimum_order_amount: 10 }]))
  vi.stubGlobal('fetch', fetch)
  render(<SistemAyarlari token="admin" />)
  fireEvent.click(await screen.findByRole('button', { name: 'Komisyonu Düzenle' }))
  fireEvent.change(screen.getByLabelText('Komisyon oranı (%)'), { target: { value: '9.50' } })
  fireEvent.click(screen.getByRole('button', { name: 'Oranı Kaydet' }))
  await screen.findByText('Komisyon oranı kaydedildi.')
  expect(fetch.mock.calls[1][0]).toMatch(/\/12\/commission-rate$/)
  expect(JSON.parse(String(fetch.mock.calls[1][1].body))).toEqual({ commission_rate: '9.50' })
  expect(screen.getByText(/9,5/)).toBeTruthy()
})

it('firmayı gerekçeyle askıya alır ve yeniden etkinleştirir', async () => {
  const row = { id: 12, company_name: 'Kayıtlı Firma', phone_number: '5552000002', status: 'approved' }
  const fetch = vi.fn(async (_url: string, options: RequestInit) => options.method === 'PATCH'
    ? json({ ...row, status: JSON.parse(String(options.body)).status }) : json([row]))
  vi.stubGlobal('fetch', fetch)
  render(<FirmaYonetimi token="admin" />)
  fireEvent.click(await screen.findByRole('button', { name: 'Detay' }))
  for (const [button, status] of [['Firmayı Askıya Al', 'suspended'], ['Firmayı Yeniden Etkinleştir', 'approved']]) {
    fireEvent.click(await screen.findByRole('button', { name: button }))
    const save = screen.getByRole<HTMLButtonElement>('button', { name: 'Durumu Kaydet' })
    expect(save.disabled).toBe(true)
    fireEvent.change(screen.getByLabelText('Gerekçe'), { target: { value: ' Denetim kararı ' } })
    fireEvent.click(save)
    await screen.findByText('Firma durumu kaydedildi.')
    expect(fetch.mock.lastCall?.[0]).toMatch(/\/12\/status$/)
    expect(JSON.parse(String(fetch.mock.lastCall?.[1].body))).toEqual({ status, reason: 'Denetim kararı' })
  }
})

it.each([['super_admin', 8, true], ['admin', 8, false], ['super_admin', 12, false]])(
  'rol işlemlerini yetkili başka hesapla sınırlar (%s, %s)', async (actorRole, actorId, canManage) => {
    const user = { id: 12, full_name: 'Test Kullanıcı', phone_number: '5552000001', created_at: '2026-12-01T09:00:00Z',
      email: null, roles: ['customer'], order_count: 0, is_active: true }
    const fetch = vi.fn(async (url: string, options: RequestInit) => {
      if (options.method === 'PUT') return json(null, 204)
      if (url.endsWith('/api/users/me')) return json({ id: actorId, roles: [actorRole] })
      return json(url.includes('?') ? { items: [user], role_options: [], has_more: false } : user)
    })
    vi.stubGlobal('fetch', fetch)
    render(<KullaniciYonetimi token="admin" />)
    fireEvent.click(await screen.findByRole('button', { name: 'Test Kullanıcı ayrıntısı' }))
    await waitFor(() => expect(screen.queryByText('Yükleniyor…')).toBeNull())
    if (!canManage) {
      expect(screen.queryByLabelText('Yönetilecek rol')).toBeNull()
      return
    }
    expect(Array.from(screen.getByLabelText<HTMLSelectElement>('Yönetilecek rol').options, option => option.value)).toEqual(['customer', 'admin'])
    fireEvent.change(screen.getByLabelText('Rol değişikliği gerekçesi'), { target: { value: 'İnceleme tamamlandı' } })
    fireEvent.click(screen.getByRole('button', { name: 'Rolü Geri Al' }))
    await screen.findByText('Kullanıcı rolü kaydedildi.')
    const [url, options] = fetch.mock.calls.find(([, options]) => options.method === 'PUT')!
    expect(url).toMatch(/\/api\/admin\/users\/12\/roles\/customer$/)
    expect(JSON.parse(String(options.body))).toEqual({ assigned: false, reason: 'İnceleme tamamlandı' })
  },
)
