import { beforeEach, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import App from '../src/App'

vi.mock('../src/GirisEkrani', () => ({ default: ({ onGirisBasarili }: { onGirisBasarili: (v: unknown) => void }) =>
  <button onClick={() => onGirisBasarili({ access_token: 'test-session', user: { id: 10, full_name: 'Test', roles: loginRoles } })}>Test Giriş</button> }))
vi.mock('../src/HaliFiyatYonetimi', () => ({ default: ({ vendorId }: { vendorId: number }) => <p>Fiyat firması: {vendorId}</p> }))
vi.mock('../src/SiparisYonetimi', () => ({ default: ({ vendorId }: { vendorId: number }) => <p>Sipariş firması: {vendorId}</p> }))

let loginRoles: string[]
let firms: { id: number; company_name: string }[]
let failed: boolean
let fetchMock: ReturnType<typeof vi.fn>
beforeEach(() => {
  loginRoles = ['vendor_owner']
  firms = [{ id: 7, company_name: 'Firma A' }]; failed = false
  fetchMock = vi.fn(async (url: string) => {
    if (url.endsWith('/api/vendors/accessible')) return new Response(JSON.stringify(failed ? { detail: 'Erişim hatası' } : firms), { status: failed ? 403 : 200 })
    if (/\/api\/orders\/vendor\/\d+$/.test(url)) return new Response(JSON.stringify([{ status: 'pending' }, { status: 'washing' }, { status: 'ready_for_delivery' }]))
    throw new Error(`Unexpected request ${url}`)
  })
  vi.stubGlobal('fetch', fetchMock)
})

it('tek firmayı girişten çözer, aynı kimliği fiyat ve sipariş ekranına taşır', async () => {
  render(<App />); fireEvent.click(screen.getByText('Test Giriş'))
  await screen.findByText('Firma A')
  await waitFor(() => expect(fetchMock.mock.calls.some(([u]) => u.endsWith('/api/orders/vendor/7'))).toBe(true))
  fireEvent.click(screen.getByRole('button', { name: 'Halı ve Fiyat Yönetimi', exact: true }))
  expect(await screen.findByText('Fiyat firması: 7')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Sipariş Yönetimi', exact: true }))
  expect(await screen.findByText('Sipariş firması: 7')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Çıkış Yap' }))
  expect(await screen.findByText('Test Giriş')).toBeTruthy()
})

it('birden fazla firmada seçim bekler ve firma değiştirmeyi uygular', async () => {
  firms.push({ id: 12, company_name: 'Firma C' })
  render(<App />); fireEvent.click(screen.getByText('Test Giriş'))
  const select = await screen.findByLabelText('Firma seçimi')
  expect(fetchMock.mock.calls.some(([u]) => u.includes('/api/orders/vendor/'))).toBe(false)
  fireEvent.change(select, { target: { value: '12' } })
  await waitFor(() => expect(fetchMock.mock.calls.some(([u]) => u.endsWith('/api/orders/vendor/12'))).toBe(true))
  fireEvent.click(screen.getByRole('button', { name: 'Halı ve Fiyat Yönetimi', exact: true }))
  expect(await screen.findByText('Fiyat firması: 12')).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Firma seçimi'), { target: { value: '7' } })
  fireEvent.click(screen.getByRole('button', { name: 'Halı ve Fiyat Yönetimi', exact: true }))
  expect(await screen.findByText('Fiyat firması: 7')).toBeTruthy()
})

it('firma bulunamazsa veya API hata verirse firma 1 kullanmaz', async () => {
  failed = true
  render(<App />); fireEvent.click(screen.getByText('Test Giriş'))
  expect(await screen.findByText('Erişim hatası')).toBeTruthy()
  expect(fetchMock.mock.calls.some(([u]) => u.includes('/api/orders/vendor/'))).toBe(false)
  failed = false; firms = []
  fireEvent.click(screen.getByRole('button', { name: 'Tekrar Dene' }))
  expect(await screen.findByText('Bu hesap için onaylı ve aktif yetkili firma bulunamadı.')).toBeTruthy()
})

it('operasyon personeline finans, personel ve rapor menülerini açmaz', async () => {
  loginRoles = ['operations_staff']
  render(<App />)
  fireEvent.click(screen.getByText('Test Giriş'))
  await screen.findByText('Firma A')
  expect(await screen.findByRole('button', { name: 'Yıkama Operasyonları', exact: true })).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Ödemeler', exact: true })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Personel Yönetimi', exact: true })).toBeNull()
  expect(screen.queryByRole('button', { name: 'Raporlar', exact: true })).toBeNull()
  expect(fetchMock.mock.calls.some(([url]) => url.includes('/finance/'))).toBe(false)
})
