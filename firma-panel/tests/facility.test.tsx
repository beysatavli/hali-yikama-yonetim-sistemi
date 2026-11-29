import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import SiparisYonetimi from '../src/SiparisYonetimi'
import YikamaOperasyonlari from '../src/YikamaOperasyonlari'

const json = (body: unknown) => new Response(JSON.stringify(body))
afterEach(() => vi.unstubAllGlobals())

it('tesis kontrolünden kesin teklife geçerken seçili halının son kontrolünü kullanır', async () => {
  const order = {
    id: 42, order_number: 'SIP-42', status: 'under_inspection', customer_id: 2, vendor_id: 7,
    items: [{ id: 13, declared_name: 'Salon', declared_carpet_type_id: 5, declared_length_m: 3, declared_width_m: 2 }],
  }
  let inspected = false
  let drafted = false
  let sent = false
  let items: unknown[] = []
  const fetch = vi.fn((url: string, options: RequestInit) => {
    expect(options.headers).toMatchObject({ Authorization: 'Bearer firm' })
    const path = new URL(url).pathname
    if (path === '/api/orders/vendor/7') return json([order])
    if (path === '/api/orders/vendor/7/42') return json(order)
    if (path === '/api/carpet-types/') return json([{ id: 5, name: 'Makine halısı' }])
    if (path === '/api/extra-services/vendor/7') return json([])
    if (path === '/api/inspections/order-item/13') {
      if (options.method === 'POST') {
        expect(JSON.parse(String(options.body))).toMatchObject({ carpet_type_id: 5, length_m: '3', width_m: '2' })
        inspected = true
        return json({ id: 17 })
      }
      return json(inspected ? [{ id: 17, version_number: 1, sqm: 6, carpet_type_id: 5, length_m: 3, width_m: 2 }] : [])
    }
    if (path === '/api/vendors/7/finance/payments') return json({ items: [], has_more: false })
    if (path === '/api/quotes/order/42') return json(drafted ? [{
      id: 19, quote_type: 'final', status: sent ? 'sent' : 'draft', version_number: 1, items, total_amount: 840,
    }] : [])
    if (path === '/api/quotes/') { drafted = true; return json({ id: 19 }) }
    if (path === '/api/quotes/19/items') {
      const body = JSON.parse(String(options.body))
      expect(body).toMatchObject({ order_item_id: 13, inspection_id: 17, quantity: 6, unit_price: '140' })
      items = [{ ...body, id: 20, line_total: 840 }]
      return json({ id: 19 })
    }
    if (path === '/api/quotes/19/send') { sent = true; return json({ id: 19 }) }
    throw new Error(path)
  })
  vi.stubGlobal('fetch', fetch)
  render(<SiparisYonetimi token="firm" vendorId={7} roles={['vendor_owner']} />)
  fireEvent.click(await screen.findByRole('button', { name: 'Detay' }))
  fireEvent.click(screen.getByRole('button', { name: 'Tesis işlemlerini aç' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Fiziksel kontrolü kaydet' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Kesin teklif taslağı oluştur' }))
  fireEvent.change(await screen.findByLabelText('Açıklama'), { target: { value: 'Halı yıkama' } })
  fireEvent.change(screen.getByLabelText('Birim fiyat (TL)'), { target: { value: '140' } })
  fireEvent.click(screen.getByRole('button', { name: 'Kalemi kaydet' }))
  await waitFor(() => expect((screen.getByRole('button', { name: 'Teklifi müşteriye gönder' }) as HTMLButtonElement).disabled).toBe(false))
  fireEvent.click(screen.getByRole('button', { name: 'Teklifi müşteriye gönder' }))
  await screen.findByText('Kesin teklif müşterinin onayına gönderildi.')
  expect(sent).toBe(true)
})

it('kalite kontrolünü halı bazında kaydeder ve paketlemeyi API geçiş listesine göre açar', async () => {
  let passed = false
  const fetch = vi.fn((url: string, options: RequestInit) => {
    const path = new URL(url).pathname
    if (path.endsWith('/operations')) {
      return json({ has_more: false, items: [{
        order_id: 42, order_number: 'SIP-42', status: 'quality_control', quote_accepted: true, payment_verified: true,
        allowed_next_statuses: passed ? ['rework', 'packaged'] : ['rework'],
        carpets: [{ order_item_id: 13, declared_name: 'Salon', quality_result: passed ? 'passed' : null }],
      }] })
    }
    if (path === '/api/order-items/13/quality-checks') {
      expect(options.method).toBe('POST')
      expect(JSON.parse(String(options.body))).toMatchObject({
        overall_result: 'passed', odor_result: 'acceptable', moisture_result: 'dry', physical_condition_result: 'unchanged',
      })
      passed = true
      return json({ id: 1 })
    }
    throw new Error(path)
  })
  vi.stubGlobal('fetch', fetch)
  render(<YikamaOperasyonlari token="firm" vendorId={7} roles={['quality_control']} />)
  fireEvent.click(await screen.findByRole('button', { name: 'SIP-42 operasyonunu aç' }))
  expect(screen.queryByRole('button', { name: 'Paketlemeyi tamamla' })).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Kalite kontrolü gir · Salon' }))
  const form = within(screen.getByRole('form', { name: 'Salon kalite kontrolü' }))
  for (const [label, value] of [['Sonuç', 'passed'], ['Koku', 'acceptable'], ['Nem', 'dry'], ['Fiziksel durum', 'unchanged']]) {
    fireEvent.change(form.getByLabelText(label), { target: { value } })
  }
  fireEvent.click(form.getByRole('button', { name: 'Kalite kontrolünü kaydet' }))
  await screen.findByRole('button', { name: 'Paketlemeyi tamamla' })
  expect(passed).toBe(true)
})
