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

describe('Sipariş API entegrasyonu', () => {
  it('sunucu durumunu ve sipariş numarasını gösterir; tutar ve ödeme uydurmaz', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response([order('washing')])))
    render(<SiparisYonetimi token="demo" vendorId={7} roles={['vendor_owner']} />)
    const row = await screen.findByRole('row', { name: /SIP-DEMO-42/ })
    expect(within(row).getByText('Yıkamada')).toBeTruthy()
    expect(within(row).getByText('Demo Müşteri')).toBeTruthy()
    expect(within(row).getByText('—')).toBeTruthy()
    expect(within(row).queryByText('Ödenmedi')).toBeNull()
    expect(within(row).getByText('Ödeme kaydı doğrulanmadı')).toBeTruthy()
  })

  it('durumu query parametresi ve İngilizce kodla değiştirir, sunucu yanıtını kullanır', async () => {
    const fetch = vi.fn().mockResolvedValueOnce(response([order()])).mockResolvedValueOnce(response(order('pickup_scheduled')))
    vi.stubGlobal('fetch', fetch)
    render(<SiparisYonetimi token="demo" vendorId={7} roles={['vendor_owner']} />)
    fireEvent.click(await screen.findByRole('button', { name: 'Detay' }))
    fireEvent.change(screen.getByLabelText('Sipariş Durumu'), { target: { value: 'pickup_scheduled' } })
    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(2))
    const [url, options] = fetch.mock.calls[1]
    expect(url).toBe(`${API_URL}/api/orders/42/status?new_status=pickup_scheduled`)
    expect(options.method).toBe('PATCH')
    expect(options.headers.Authorization).toBe('Bearer demo')
    expect(options.body).toBeUndefined()
    await waitFor(() => expect((screen.getByLabelText('Sipariş Durumu') as HTMLSelectElement).value).toBe('pickup_scheduled'))
  })

  it('reddedilen durum değişikliğini ekrana başarılıymış gibi uygulamaz', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(response([order()]))
      .mockResolvedValueOnce(response({ detail: 'Bu işlem için firmada aktif yetkiniz yok.' }, 403)))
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
