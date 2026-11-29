import { fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import IcerikYonetimi from '../src/IcerikYonetimi'
import OrderHistory from '../src/OrderHistory'

const body = (value: unknown, status = 200) => new Response(JSON.stringify(value), { status })
afterEach(() => vi.unstubAllGlobals())

it('leke kataloğunu okur ve düzenlemeyi doğru kimlikle kaydeder', async () => {
  const row = { id: 9, code: 'tea', name: 'Çay', description: null, is_active: true, requires_description: false }
  const fetch = vi.fn(async (url: string, options: RequestInit) =>
    options.method === 'PUT' ? body(row) : body({ items: url.includes('/stains') ? [row] : [], has_more: false }))
  vi.stubGlobal('fetch', fetch)
  render(<IcerikYonetimi token="admin" />)
  fireEvent.click(screen.getByRole('button', { name: 'Leke Türleri' }))
  fireEvent.click(await screen.findByRole('button', { name: 'Düzenle' }))
  fireEvent.change(screen.getByLabelText('Ad'), { target: { value: 'Çay lekesi' } })
  fireEvent.click(screen.getByLabelText('Açıklama zorunlu'))
  fireEvent.click(screen.getByRole('button', { name: 'Kaydet' }))
  await screen.findByText('Katalog kaydı kaydedildi.')
  const [url, options] = fetch.mock.calls.find(([, request]) => request.method === 'PUT')!
  expect(url).toMatch(/\/api\/admin\/catalog\/stains\/9$/)
  expect(JSON.parse(String(options.body))).toEqual({ name: 'Çay lekesi', description: null, is_active: true, requires_description: true })
})

it('seçili ilin ilçelerini okur ve yeni ilçeyi ilgili il altında kaydeder', async () => {
  const fetch = vi.fn(async (url: string, options: RequestInit) => {
    if (options.method === 'POST') return body({ id: 17, name: 'Yeni İlçe', city_id: 8 }, 201)
    if (url.includes('/8/districts')) return body([{ id: 12, name: 'Mevcut İlçe' }])
    if (url.includes('/locations/cities')) return body([{ id: 8, name: 'Ankara', plate_code: '06' }])
    return body({ items: [], has_more: false })
  })
  vi.stubGlobal('fetch', fetch)
  render(<IcerikYonetimi token="admin" />)
  fireEvent.click(screen.getByRole('button', { name: 'İl ve İlçeler' }))
  await screen.findByRole('option', { name: /Ankara/ })
  fireEvent.change(screen.getByLabelText('İl'), { target: { value: '8' } })
  await screen.findByText('Mevcut İlçe')
  fireEvent.click(screen.getByRole('button', { name: 'İlçe Ekle' }))
  const form = within(screen.getByRole('group', { name: 'Yeni ilçe' }))
  fireEvent.change(form.getByLabelText('Ad'), { target: { value: 'Yeni İlçe' } })
  fireEvent.click(form.getByRole('button', { name: 'Kaydet' }))
  await screen.findByText('Konum kaydedildi.')
  expect(fetch.mock.calls.find(([, request]) => request.method === 'POST')?.[0]).toMatch(/\/api\/admin\/locations\/cities\/8\/districts$/)
})

it('AI analizinde model ve doğrulanmış bulguları gösterir', async () => {
  const fetch = vi.fn().mockResolvedValue(body({ items: [{ event_id: 1, reference_id: 4, kind: 'ai_analysis',
    status: 'succeeded', occurred_at: '2026-11-29T00:00:00Z', order_item_id: 2,
    details: { model_name: 'demo', model_version: '1', result: { image_usable: true, findings: [
      { kind: 'stain', label: 'Çay lekesi', confidence: 0.9 },
    ] } } }], has_more: false }))
  vi.stubGlobal('fetch', fetch)
  render(<OrderHistory id={7} token="admin" />)
  expect(await screen.findByText(/Fotoğraf #4.*Model demo/)).toBeTruthy()
  expect(screen.getByText(/Çay lekesi.*Güven/)).toBeTruthy()
  expect(fetch.mock.calls[0][0]).toMatch(/\/api\/admin\/orders\/7\/timeline\?/)
})
