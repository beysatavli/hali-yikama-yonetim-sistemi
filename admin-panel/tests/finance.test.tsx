import { fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import OdemeYonetimi from '../src/OdemeYonetimi'

const created = '2026-11-25T12:00:00+03:00'
const payment = {
  id: 3, order_number: 'SIP-3', customer_name: 'Demo Müşteri', vendor_name: 'Demo Firma',
  amount: '90.00', currency: 'TRY', status: 'unverified', created_at: created,
  provider: 'demo_rehearsal', paid_at: null,
}
const json = (body: unknown) => new Response(JSON.stringify(body))
const amount = (value: number) => value.toLocaleString('tr-TR', { style: 'currency', currency: 'TRY' })
const history = (new_status: string, old_status = 'processing') => ({
  items: [{ id: 7, old_status, new_status, changed_at: created }], has_more: false,
})

function financeFetch(read: (url: URL) => Response) {
  const fetch = vi.fn((url: string, options: RequestInit) => {
    expect(options).toMatchObject({ method: 'GET', headers: { Authorization: 'Bearer admin-test' } })
    return read(new URL(url))
  })
  vi.stubGlobal('fetch', fetch)
  return fetch
}

afterEach(() => vi.unstubAllGlobals())

it('filtrelenen ödeme özetini sunucudan alır ve doğrulanmamış ödemeyi ayırt eder', async () => {
  const fetch = financeFetch((url) => {
    if (url.pathname === '/api/admin/payments/3/history') return json(history('succeeded'))
    if (url.pathname === '/api/admin/payments') {
      const filtered = url.searchParams.has('status')
      return json({
        items: url.searchParams.get('offset') === '0' ? [payment] : [], has_more: !filtered && url.searchParams.get('offset') === '0',
        summary: { attempt_count: 31, verified_count: filtered ? 0 : 28, gross_collected: filtered ? '0' : '10000000000000000.79', currency: 'TRY' },
      })
    }
    throw new Error(url.pathname)
  })
  render(<OdemeYonetimi token="admin-test" />)
  expect(await screen.findByRole('cell', { name: 'Doğrulanmadı' })).toBeTruthy()
  const summary = within(screen.getByRole('region', { name: 'Filtrelenen ödemelerin özeti' }))
  expect(summary.getByText('₺10.000.000.000.000.000,79')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Ödeme #3 ayrıntısı' }))
  expect(await screen.findByText(/İşleniyor → Başarı durumu kaydedildi/)).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Ayrıntıyı Kapat' }))
  fireEvent.click(screen.getByRole('button', { name: 'Sonraki' }))
  await screen.findByText('Sayfa 2')
  fireEvent.change(screen.getByLabelText('Durum'), { target: { value: 'unverified' } })
  await screen.findByText('Sayfa 1')
  fireEvent.change(screen.getByLabelText('Sipariş, müşteri veya firma'), { target: { value: ' SIP-3 ' } })
  fireEvent.click(screen.getByRole('button', { name: 'Ara' }))
  await screen.findByRole('cell', { name: 'Doğrulanmadı' })
  const url = new URL(fetch.mock.calls.at(-1)![0])
  expect(Object.fromEntries(url.searchParams)).toEqual({ offset: '0', limit: '25', q: 'SIP-3', status: 'unverified' })
  expect(screen.getByText(amount(0))).toBeTruthy()
})

it('iade ayrıntısını, komisyon kaydını ve hakediş geçmişini ayrı uçlardan okur', async () => {
  const refund = {
    id: 5, payment_id: 3, order_number: 'SIP-3', customer_name: 'Demo Müşteri', vendor_name: 'Demo Firma',
    amount: '5.25', currency: 'TRY', status: 'succeeded', created_at: created, refunded_at: created,
  }
  const fetch = financeFetch((url) => {
    switch (url.pathname) {
      case '/api/admin/payments':
        return json({ items: [], has_more: false, summary: { attempt_count: 0, verified_count: 0, gross_collected: '0', currency: 'TRY' } })
      case '/api/admin/refunds':
        return json({ items: [refund], has_more: false })
      case '/api/admin/refunds/5':
        return json({ ...refund, reason: 'Kısmi iade örneği', provider: 'demo_rehearsal', payment_amount: '90.00' })
      case '/api/admin/refunds/5/history':
        return json(history('succeeded'))
      case '/api/vendors/admin':
        return json([{ id: 7, company_name: 'Demo Firma' }])
      case '/api/admin/finance/commissions':
        return json({ items: [{
          id: 14, payment_id: 3, vendor_name: 'Demo Firma', gross_amount: '90.00', currency: 'TRY',
          commission_rate: '12.50', commission_amount: '11.25', vendor_net_amount: '78.75', created_at: created,
        }], has_more: false })
      case '/api/admin/finance/payouts':
        return json({ items: [{
          id: 21, vendor_name: 'Demo Firma', amount: '78.75', currency: 'TRY', status: 'processing',
          provider: 'demo_rehearsal', requested_at: created, paid_at: null,
        }], has_more: false })
      case '/api/admin/finance/payouts/21/history':
        return json(history('processing', 'pending'))
      default:
        throw new Error(url.pathname)
    }
  })
  render(<OdemeYonetimi token="admin-test" />)
  await screen.findByText('Ödeme bulunamadı.')
  fireEvent.click(screen.getByRole('button', { name: 'İadeler' }))
  fireEvent.click(await screen.findByRole('button', { name: 'İade #5 ayrıntısı' }))
  expect(await screen.findByText('Kısmi iade örneği')).toBeTruthy()
  expect(await screen.findByText(/İşleniyor → İade tamamlandı/)).toBeTruthy()

  fireEvent.click(screen.getByRole('button', { name: 'Komisyonlar' }))
  await screen.findByRole('option', { name: 'Demo Firma' })
  fireEvent.change(screen.getByLabelText('Firma'), { target: { value: '7' } })
  expect(await screen.findByRole('cell', { name: amount(11.25) })).toBeTruthy()
  expect(screen.getByRole('cell', { name: amount(78.75) })).toBeTruthy()
  expect(fetch.mock.calls.at(-1)?.[0]).toContain('vendor_id=7')

  fireEvent.click(screen.getByRole('button', { name: 'Hakedişler' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Hakediş #21 ayrıntısı' }))
  expect(await screen.findByText(/Bekliyor → İşleniyor/)).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Durum'), { target: { value: 'processing' } })
  await screen.findByRole('cell', { name: 'İşleniyor' })
  expect(fetch.mock.calls.at(-1)?.[0]).toContain('status=processing')
  expect(screen.queryByRole('region', { name: 'Hakediş ayrıntısı' })).toBeNull()
})
