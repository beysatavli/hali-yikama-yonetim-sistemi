import { fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import Raporlar from '../src/Raporlar'

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
const bucket = {
  start_date: '2026-11-02', end_date_exclusive: '2026-11-09', order_count: 2,
  delivered_order_count: 1, verified_gross_collected: '10000000000000000.79',
}
const report = { ...bucket, currency: 'TRY', commission_amount: '84.00', refunded_amount: '25.00', paid_out_amount: '50.00', buckets: [bucket] }
afterEach(() => vi.unstubAllGlobals())

it('dönem seçenekleriyle firmaya özel sunucu toplamlarını ve kuruşları gösterir', async () => {
  const fetch = vi.fn((url: string, options: RequestInit) => {
    const endpoint = new URL(url)
    expect(endpoint.pathname).toBe('/api/vendors/7/finance/report')
    expect(options).toMatchObject({ method: 'GET', headers: { Authorization: 'Bearer firm' } })
    return json(report)
  })
  vi.stubGlobal('fetch', fetch)
  render(<Raporlar vendorId={7} token="firm" />)
  const totals = within(await screen.findByRole('region', { name: 'Dönem özeti' }))
  expect(totals.getByText('₺10.000.000.000.000.000,79')).toBeTruthy()
  expect(totals.getByText('₺84,00')).toBeTruthy()
  expect(totals.getByText('₺25,00')).toBeTruthy()
  expect(totals.getByText('₺50,00')).toBeTruthy()
  expect(screen.getByText(/İstanbul saati/).textContent).not.toContain('9 Kas')
  fireEvent.change(screen.getByLabelText('Rapor dönemi'), { target: { value: 'weekly' } })
  await screen.findByRole('region', { name: 'Dönem özeti' })
  expect(fetch.mock.calls.at(-1)?.[0]).toContain('period=weekly')
  fireEvent.change(screen.getByLabelText('Sipariş durumu'), { target: { value: 'delivered' } })
  await screen.findByRole('region', { name: 'Dönem özeti' })
  expect(fetch.mock.calls.at(-1)?.[0]).toContain('status=delivered')
})

it('geçersiz özel aralığı durdurur ve geçerli tarihleri sunucuya gönderir', async () => {
  const fetch = vi.fn((url: string) => {
    expect(new URL(url).pathname).toBe('/api/vendors/7/finance/report')
    return json(report)
  })
  vi.stubGlobal('fetch', fetch)
  render(<Raporlar vendorId={7} token="firm" />)
  await screen.findByRole('region', { name: 'Dönem özeti' })
  fireEvent.change(screen.getByLabelText('Rapor dönemi'), { target: { value: 'custom' } })
  fireEvent.change(screen.getByLabelText('Başlangıç tarihi'), { target: { value: '2026-11-09' } })
  fireEvent.change(screen.getByLabelText('Bitiş tarihi'), { target: { value: '2026-11-02' } })
  fireEvent.click(screen.getByRole('button', { name: 'Raporu getir' }))
  expect(await screen.findByRole('alert')).toBeTruthy()
  expect(fetch).toHaveBeenCalledTimes(1)
  fireEvent.change(screen.getByLabelText('Bitiş tarihi'), { target: { value: '2026-11-15' } })
  fireEvent.click(screen.getByRole('button', { name: 'Raporu getir' }))
  await screen.findByRole('region', { name: 'Dönem özeti' })
  const params = new URL(fetch.mock.calls.at(-1)![0]).searchParams
  expect(Object.fromEntries(params)).toEqual({ period: 'custom', start_date: '2026-11-09', end_date: '2026-11-15' })
})
