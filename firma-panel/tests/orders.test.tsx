import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import SiparisYonetimi from '../src/SiparisYonetimi'
import { API_URL } from '../src/api'

const order = (status = 'pending') => ({
  id: 42, order_number: 'SIP-DEMO-42', customer_id: 15, vendor_id: 7,
  status, customer_note: 'Hassas yıkama', created_at: '2026-11-18T12:00:00Z',
  addresses: [{ address_type: 'pickup', recipient_name: 'Demo Müşteri', recipient_phone: '5550000000' }],
  items: [{ id: 1, declared_sqm: 6 }],
})
const response = (body: unknown, status = 200) => new Response(JSON.stringify(body), {
  status, headers: { 'Content-Type': 'application/json' },
})
afterEach(() => vi.unstubAllGlobals())

function statusFetch(update: Response) {
  return vi.fn((url: string, options?: RequestInit) => Promise.resolve(
    options?.method === 'PATCH' ? update
      : url.includes('/api/quotes/') ? response([]) : url.includes('/finance/') ? response({ items: [], has_more: false }) : response([order()])
  ))
}

describe('Sipariş API entegrasyonu', () => {
  it('sunucu durumunu ve sipariş numarasını gösterir; tutar ve ödeme uydurmaz', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response([order('washing')])))
    render(<SiparisYonetimi token="demo" vendorId={7} roles={['vendor_owner']} />)
    const row = await screen.findByRole('row', { name: /SIP-DEMO-42/ })
    expect(within(row).getByText('Yıkamada')).toBeTruthy()
    expect(within(row).getByText('Demo Müşteri')).toBeTruthy()
    expect(within(row).getAllByText('Detayda')).toHaveLength(2)
    expect(within(row).queryByText('Ödenmedi')).toBeNull()
  })

  it('durumu query parametresi ve İngilizce kodla değiştirir, sunucu yanıtını kullanır', async () => {
    const fetch = statusFetch(response(order('pickup_scheduled')))
    vi.stubGlobal('fetch', fetch)
    render(<SiparisYonetimi token="demo" vendorId={7} roles={['vendor_owner']} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Detay' }))
    fireEvent.change(screen.getByLabelText('Sipariş Durumu'), { target: { value: 'pickup_scheduled' } })
    await waitFor(() => expect(fetch.mock.calls.some(([, options]) => options?.method === 'PATCH')).toBe(true))
    const [url, options] = fetch.mock.calls.find(([, options]) => options?.method === 'PATCH')!
    expect(url).toBe(`${API_URL}/api/orders/42/status?new_status=pickup_scheduled`)
    expect(options?.method).toBe('PATCH')
    expect((options?.headers as Record<string, string>).Authorization).toBe('Bearer demo')
    expect(options?.body).toBeUndefined()
    await waitFor(() => expect((screen.getByLabelText('Sipariş Durumu') as HTMLSelectElement).value).toBe('pickup_scheduled'))
  })

  it('reddedilen durum değişikliğini ekrana başarılıymış gibi uygulamaz', async () => {
    vi.stubGlobal('fetch', statusFetch(response({ detail: 'Bu işlem için firmada aktif yetkiniz yok.' }, 403)))
    render(<SiparisYonetimi token="demo" vendorId={7} roles={['vendor_owner']} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Detay' }))
    fireEvent.change(screen.getByLabelText('Sipariş Durumu'), { target: { value: 'pickup_scheduled' } })
    expect((await screen.findByRole('alert')).textContent).toContain('aktif yetkiniz yok')
    expect((screen.getByLabelText('Sipariş Durumu') as HTMLSelectElement).value).toBe('pending')
  })

  it('giriş süresi dolduğunda boş sipariş listesiyle başarı izlenimi vermez', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response({ detail: 'Expired' }, 401)))
    render(<SiparisYonetimi token="expired" vendorId={7} roles={['vendor_owner']} />)
    expect((await screen.findByRole('alert')).textContent).toContain('Oturumunuz sona erdi')
    expect(screen.queryByText('Aramanıza uygun sipariş bulunamadı.')).toBeNull()
  })

  it('kurye için randevu onayı ve iptal seçenekleri göstermez', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response([order('pickup_scheduled')])))
    render(<SiparisYonetimi token="courier" vendorId={7} roles={['courier']} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Detay' }))
    const select = screen.getByLabelText('Sipariş Durumu')
    expect(within(select).getByRole('option', { name: 'Teslim Alındı' })).toBeTruthy()
    expect(within(select).queryByRole('option', { name: 'İptal Edildi' })).toBeNull()
  })

  it('bilinmeyen sunucu durumunu talep alındı olarak değiştirmez', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response([order('future_status')])))
    render(<SiparisYonetimi token="demo" vendorId={7} roles={['vendor_owner']} />)
    expect(await screen.findByText('Bilinmeyen durum (future_status)')).toBeTruthy()
  })
})

it('yeni teslimat akışında taşıma ve müşteri onayını atlayan doğrudan geçiş sunmaz', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response([order('ready_for_delivery')])))
  render(<SiparisYonetimi token="owner" vendorId={7} roles={['vendor_owner']} />)
  fireEvent.click(await screen.findByRole('button', { name: 'Detay' }))
  const select = screen.getByLabelText('Sipariş Durumu') as HTMLSelectElement
  expect(select.disabled).toBe(true)
  expect(within(select).queryByRole('option', { name: 'Dağıtımda' })).toBeNull()
})

it('aramayı ve durum filtresini birlikte uygular, yenilemede seçimleri korur', async () => {
  const fetch = vi.fn()
    .mockResolvedValueOnce(response([order(), { ...order('washing'), id: 43, order_number: 'SIP-DEMO-43' }]))
    .mockResolvedValueOnce(response([order('washing')]))
  vi.stubGlobal('fetch', fetch)
  render(<SiparisYonetimi token="owner" vendorId={7} roles={['vendor_owner']} />)

  await screen.findByRole('row', { name: /SIP-DEMO-42/ })
  const search = screen.getByRole('searchbox')
  fireEvent.change(search, { target: { value: ' sip-demo-42 ' } })
  expect(screen.queryByRole('row', { name: /SIP-DEMO-43/ })).toBeNull()
  fireEvent.change(search, { target: { value: '(555) 000-0000' } })
  expect(screen.getByRole('row', { name: /SIP-DEMO-43/ })).toBeTruthy()
  fireEvent.change(search, { target: { value: ' DEMO MÜŞTERİ ' } })
  const filter = screen.getByLabelText<HTMLSelectElement>('Duruma göre filtrele')
  fireEvent.change(filter, { target: { value: 'washing' } })
  expect(screen.queryByRole('row', { name: /SIP-DEMO-42/ })).toBeNull()

  fireEvent.click(screen.getByRole('button', { name: 'Verileri Yenile' }))
  await screen.findByRole('row', { name: /SIP-DEMO-42/ })
  expect(screen.queryByRole('row', { name: /SIP-DEMO-43/ })).toBeNull()
  expect(filter.value).toBe('washing')
  expect((search as HTMLInputElement).value).toBe(' DEMO MÜŞTERİ ')
  expect(fetch).toHaveBeenLastCalledWith(`${API_URL}/api/orders/vendor/7`, expect.objectContaining({ method: 'GET' }))
})

it.each([
  [[], 'Kabul edilmiş kesin teklif bulunmuyor.'],
  [[{ quote_type: 'estimate', total_amount: 80, decision: null },
    { quote_type: 'final', total_amount: 300, decision: { decision: 'rejected', total_amount: 300, currency: 'TRY' } }],
  'Kabul edilmiş kesin teklif bulunmuyor.'],
  [[{ quote_type: 'final', total_amount: 999, decision: { decision: 'accepted', total_amount: 245.5, currency: 'TRY' } }],
  (245.5).toLocaleString('tr-TR', { style: 'currency', currency: 'TRY' })],
])('detayda kesin teklif kararını ödemeden ayrı gösterir (%#)', async (quotes, expected) => {
  const fetch = vi.fn().mockResolvedValueOnce(response([{
    ...order(), items: [{ id: 1, declared_name: 'Salon halısı', declared_sqm: 6 }],
    addresses: [{ ...order().addresses[0], address_line: 'Örnek Sokak' }],
  }])).mockResolvedValueOnce(response(quotes))
    .mockResolvedValueOnce(response({ items: [], has_more: false }))
  vi.stubGlobal('fetch', fetch)
  render(<SiparisYonetimi token="owner" vendorId={7} roles={['vendor_owner']} />)
  fireEvent.click(await screen.findByRole('button', { name: 'Detay' }))
  const dialog = within(screen.getByRole('dialog'))
  expect(await dialog.findByText(expected)).toBeTruthy()
  expect(dialog.getByText('Salon halısı · 6 m²')).toBeTruthy()
  expect(dialog.getByText('Örnek Sokak')).toBeTruthy()
  expect(await dialog.findByText('Ödeme kaydı bulunmuyor.')).toBeTruthy()
  expect(fetch).toHaveBeenCalledWith(`${API_URL}/api/quotes/order/42`, expect.objectContaining({ method: 'GET' }))
  fireEvent.click(dialog.getByRole('button', { name: 'Kapat' }))
  expect(screen.queryByRole('dialog')).toBeNull()
})

it('teklif isteği başarısız olduğunda teklif yokmuş gibi göstermez', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(response([order()]))
    .mockResolvedValueOnce(response({ detail: 'Yetki hatası' }, 403))
    .mockResolvedValueOnce(response({ items: [], has_more: false })))
  render(<SiparisYonetimi token="owner" vendorId={7} roles={['vendor_owner']} />)
  fireEvent.click(await screen.findByRole('button', { name: 'Detay' }))
  expect((await screen.findByRole('alert')).textContent).toContain('Teklif tutarı alınamadı')
  expect(screen.queryByText('Kabul edilmiş kesin teklif bulunmuyor.')).toBeNull()
})

it('yalnız seçili siparişin doğrulanmış ödemesini gösterir', async () => {
  const fetch = vi.fn(async (url: string) => {
    if (url.includes('/finance/')) return response({ items: [
      { order_id: 19, status: 'verified', amount: '990.00', currency: 'TRY' },
      { order_id: 42, status: 'verified', amount: '245.50', currency: 'TRY' },
    ], has_more: false })
    if (url.includes('/api/quotes/')) return response([])
    return response([order()])
  })
  vi.stubGlobal('fetch', fetch)
  render(<SiparisYonetimi token="owner" vendorId={7} roles={['vendor_owner']} />)
  fireEvent.click(await screen.findByRole('button', { name: 'Detay' }))
  const dialog = within(screen.getByRole('dialog'))
  expect(await dialog.findByText(/Doğrulandı.*245,50/)).toBeTruthy()
  expect(dialog.queryByText(/990,00/)).toBeNull()
  expect(fetch).toHaveBeenCalledWith(`${API_URL}/api/vendors/7/finance/payments?q=%2342&offset=0&limit=25`, expect.anything())
})
