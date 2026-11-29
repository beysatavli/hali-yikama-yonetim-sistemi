import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import SiparisYonetimi from '../src/SiparisYonetimi'
import SikayetYonetimi from '../src/SikayetYonetimi'

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
const created = '2026-11-25T12:00:00+03:00'
afterEach(() => vi.unstubAllGlobals())

it('admin siparişini ve gerçek teslim kanıtı geçmişini kimlikli isteklerle gösterir', async () => {
  const item = {
    id: 3, order_number: 'SIP-GERCEK', customer_name: 'Demo Müşteri', vendor_name: 'Demo Firma', status: 'delivered',
    carpet_count: 1, amount: '250.00', currency: 'TRY', created_at: created, payment_status: 'succeeded', payment_verified: true,
  }
  const fetch = vi.fn((url: string, options: RequestInit) => {
    expect((options.headers as Record<string, string>).Authorization).toBe('Bearer admin-test')
    const path = new URL(url).pathname
    if (path === '/api/admin/orders') return json({ items: [item], has_more: false })
    if (path === '/api/admin/orders/3') return json({ ...item, carpets: [{ id: 1, declared_name: 'Salon Halısı' }] })
    if (path === '/api/admin/orders/3/timeline') return json({ items: [
      { event_id: 7, reference_id: 7, kind: 'delivery_proof', status: 'qr', occurred_at: created },
    ], has_more: false })
    throw new Error(path)
  })
  vi.stubGlobal('fetch', fetch)
  render(<SiparisYonetimi token="admin-test" />)
  await screen.findByRole('cell', { name: 'Teslim Edildi' })
  fireEvent.click(screen.getByRole('button', { name: 'SIP-GERCEK ayrıntısı' }))
  await screen.findByText(/Teslim kanıtı/)
  fireEvent.change(screen.getByLabelText('Durum'), { target: { value: 'delivered' } })
  await waitFor(() => expect(fetch.mock.calls.some(([url]) => url.includes('status=delivered'))).toBe(true))
})

it('şikâyet kararını gerekçesiyle kaydeder ve sunucudan yeniden okur', async () => {
  const item = {
    id: 8, order_id: 3, vendor_id: 7, status: 'open', category: 'pricing', description: 'Fiyat bildirimi',
    resolution: null, created_at: created,
  }
  const note = 'Kesin fiyat kaydı incelendi.'
  let resolved = false
  const fetch = vi.fn((url: string, options: RequestInit) => {
    if (new URL(url).pathname.endsWith('/8')) {
      expect(options.method).toBe('PATCH')
      expect(JSON.parse(options.body as string)).toEqual({ status: 'resolved', resolution: note })
      resolved = true
      return json({ ...item, status: 'resolved', resolution: note })
    }
    return json({ items: [resolved ? { ...item, status: 'resolved', resolution: note } : item], has_more: false })
  })
  vi.stubGlobal('fetch', fetch)
  render(<SikayetYonetimi token="admin-test" />)
  fireEvent.click(await screen.findByRole('button', { name: 'Şikâyeti İşle' }))
  fireEvent.change(screen.getByLabelText('Karar'), { target: { value: 'resolved' } })
  fireEvent.change(screen.getByLabelText('Gerekçe'), { target: { value: note } })
  fireEvent.click(screen.getByRole('button', { name: 'Kararı Kaydet' }))
  await screen.findByText('Sonuç · ' + note)
  expect(screen.queryByRole('button', { name: 'Şikâyeti İşle' })).toBeNull()
})
