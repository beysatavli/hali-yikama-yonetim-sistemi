import { fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import OdemeYonetimi from '../src/OdemeYonetimi'

const created = '2026-11-25T12:00:00+03:00'
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
const payment = {
  id: 5, order_number: 'SIP-5', customer_name: 'Demo Müşteri', status: 'unverified',
  amount: '840.00', currency: 'TRY', provider: 'demo_rehearsal', created_at: created, paid_at: null,
}
const summary = { attempt_count: 30, verified_count: 28, gross_collected: '10000000000000000.79', currency: 'TRY' }

function financeFetch(handler: (url: URL) => Response) {
  const fetch = vi.fn((url: string, options: RequestInit) => {
    expect(options.method).toBe('GET')
    expect(options.headers).toMatchObject({ Authorization: 'Bearer firm' })
    return handler(new URL(url))
  })
  vi.stubGlobal('fetch', fetch)
  return fetch
}

afterEach(() => vi.unstubAllGlobals())

it('firma ödemelerinde sunucu özetini ve doğrulama durumunu gösterir, filtreler sayfayı başa alır', async () => {
  const fetch = financeFetch((url) => {
    expect(url.pathname).toBe('/api/vendors/7/finance/payments')
    const first = url.searchParams.get('offset') === '0'
    const filtered = url.searchParams.has('status')
    return json({ items: first ? [payment] : [], has_more: first && !filtered,
      summary: filtered ? { ...summary, verified_count: 0, gross_collected: '0' } : summary })
  })
  render(<OdemeYonetimi vendorId={7} token="firm" />)

  await screen.findByRole('cell', { name: 'Doğrulanmadı' })
  const totals = within(screen.getByRole('region', { name: 'Filtrelenen ödemelerin özeti' }))
  expect(totals.getByText('₺10.000.000.000.000.000,79')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Sonraki' }))
  await screen.findByText('Sayfa 2')
  fireEvent.change(screen.getByLabelText('Durum'), { target: { value: 'unverified' } })
  await screen.findByText('Sayfa 1')
  fireEvent.change(screen.getByLabelText('Sipariş veya müşteri'), { target: { value: ' SIP-5 ' } })
  fireEvent.click(screen.getByRole('button', { name: 'Ara' }))
  await screen.findByRole('cell', { name: 'Doğrulanmadı' })
  const query = new URL(fetch.mock.calls.at(-1)![0]).searchParams
  expect(Object.fromEntries(query)).toEqual({ offset: '0', limit: '25', q: 'SIP-5', status: 'unverified' })
  expect(screen.getByText('₺0,00')).toBeTruthy()
})

it('iade, komisyon ve hakedişi firma kapsamındaki ayrı uçlardan okur', async () => {
  const fetch = financeFetch((url) => {
    switch (url.pathname) {
      case '/api/vendors/12/finance/payments':
        return json({ items: [], has_more: false, summary: { ...summary, gross_collected: '0' } })
      case '/api/vendors/12/finance/refunds':
        return json({ items: [{ id: 7, order_number: 'SIP-5', customer_name: 'Demo Müşteri', payment_id: 5,
          amount: '25.00', currency: 'TRY', status: 'succeeded', created_at: created, refunded_at: created }], has_more: false })
      case '/api/vendors/12/finance/commissions':
        return json({ items: [{ id: 8, payment_id: 5, order_id: 3, gross_amount: '840.00', commission_rate: '10.00',
          commission_amount: '84.00', vendor_net_amount: '756.00', currency: 'TRY', created_at: created }], has_more: false })
      case '/api/vendors/12/finance/payouts':
        return json({ items: [{ id: 9, status: 'pending', amount: '50.00', currency: 'TRY', provider: 'demo_rehearsal',
          requested_at: created, paid_at: null }], has_more: false })
      default:
        throw new Error(url.pathname)
    }
  })
  render(<OdemeYonetimi vendorId={12} token="firm" />)
  await screen.findByText('Ödeme bulunamadı.')
  fireEvent.click(screen.getByRole('button', { name: 'İadeler' }))
  await screen.findByRole('cell', { name: 'İade tamamlandı' })
  expect(screen.getByRole('cell', { name: '₺25,00' })).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Komisyonlar' }))
  await screen.findByRole('cell', { name: '₺84,00' })
  expect(screen.getByRole('cell', { name: '₺756,00' })).toBeTruthy()
  expect(screen.queryByLabelText('Durum')).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Hakedişler' }))
  await screen.findByRole('cell', { name: '₺50,00' })
  fireEvent.change(screen.getByLabelText('Durum'), { target: { value: 'pending' } })
  await screen.findByRole('cell', { name: 'Bekliyor' })
  expect(fetch.mock.calls.at(-1)?.[0]).toContain('status=pending')
})

it('yetki hatasında boş ödeme listesi veya tahsilat özeti göstermez', async () => {
  financeFetch(() => json({ detail: 'Bu firma için aktif göreviniz bu işleme yetmiyor.' }, 403))
  render(<OdemeYonetimi vendorId={7} token="firm" />)
  const alert = await screen.findByRole('alert')
  expect(alert.textContent).toContain('aktif göreviniz')
  expect(screen.queryByText('Ödeme bulunamadı.')).toBeNull()
  expect(screen.queryByText('Brüt Tahsilat')).toBeNull()
})
