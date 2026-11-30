import { fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import KampanyaBildirimYonetimi from '../src/KampanyaBildirimYonetimi'

const campaigns = '/api/admin/campaigns'
const templates = '/api/admin/notification-templates'
const json = (body: unknown) => new Response(JSON.stringify(body))

function mockAdmin(read: (url: URL, method: string, body: Record<string, unknown>) => Response) {
  const fetch = vi.fn((url: string, options: RequestInit) => {
    expect(options.headers).toMatchObject({ Authorization: 'Bearer admin-test' })
    return read(new URL(url), options.method ?? 'GET', options.body ? JSON.parse(String(options.body)) : {})
  })
  vi.stubGlobal('fetch', fetch)
  return fetch
}

afterEach(() => vi.unstubAllGlobals())

it('kampanya taslağı oluşturur, sunucuda filtreler ve etkinleştirip duraklatır', async () => {
  let campaign: Record<string, unknown> | undefined
  const fetch = mockAdmin((url, method, body) => {
    if (url.pathname === '/api/vendors/admin') return json([])
    if (url.pathname === campaigns && method === 'GET') {
      const status = url.searchParams.get('status')
      return json(campaign && (!status || campaign.status === status) ? [campaign] : [])
    }
    if (url.pathname === campaigns && method === 'POST') {
      expect(body).toMatchObject({ name: 'Sunum indirimi', discount_value: '10', vendor_id: null })
      campaign = { ...body, id: 7, status: 'draft' }
      return json(campaign)
    }
    if (url.pathname === campaigns + '/7/status' && method === 'PATCH') {
      expect(['active', 'paused']).toContain(body.status)
      campaign = { ...campaign, status: body.status }
      return json(campaign)
    }
    throw new Error(method + ' ' + url.pathname)
  })

  render(<KampanyaBildirimYonetimi token="admin-test" />)
  await screen.findByText('Kampanya bulunamadı.')
  fireEvent.click(screen.getByRole('button', { name: 'Yeni kampanya' }))
  fireEvent.change(screen.getByLabelText('Kampanya adı'), { target: { value: 'Sunum indirimi' } })
  fireEvent.change(screen.getByLabelText('İndirim değeri'), { target: { value: '10' } })
  fireEvent.change(screen.getByLabelText('Başlangıç (cihaz saati)'), { target: { value: '2026-11-25T12:00' } })
  fireEvent.change(screen.getByLabelText('Bitiş (cihaz saati)'), { target: { value: '2026-11-26T12:00' } })
  fireEvent.click(screen.getByRole('button', { name: 'Taslak kampanya oluştur' }))
  await screen.findByRole('rowheader', { name: 'Sunum indirimi' })
  fireEvent.click(screen.getByRole('button', { name: 'Etkinleştir' }))
  await screen.findByRole('cell', { name: 'Etkin' })
  fireEvent.click(screen.getByRole('button', { name: 'Duraklat' }))
  await screen.findByRole('cell', { name: 'Duraklatıldı' })

  fireEvent.change(screen.getByLabelText('Kampanya durumu'), { target: { value: 'paused' } })
  await screen.findByRole('cell', { name: 'Duraklatıldı' })
  fireEvent.change(screen.getByLabelText('Kampanya adı, kodu veya açıklaması'), { target: { value: ' Sunum ' } })
  fireEvent.click(screen.getByRole('button', { name: 'Ara' }))
  await screen.findByRole('cell', { name: 'Duraklatıldı' })
  expect(Object.fromEntries(new URL(fetch.mock.calls.at(-1)![0]).searchParams)).toEqual({
    offset: '0', limit: '26', q: 'Sunum', status: 'paused',
  })
})

it('pasif şablon kaydeder ve değişkenlerle API önizlemesini alır', async () => {
  let template: Record<string, unknown> | undefined
  mockAdmin((url, method, body) => {
    if (url.pathname === campaigns || url.pathname === '/api/vendors/admin') return json([])
    if (url.pathname === templates && method === 'GET') {
      return json({ items: template ? [template] : [], has_more: false })
    }
    if (url.pathname === templates && method === 'POST') {
      expect(body).toMatchObject({ channel: 'in_app', locale: 'tr-TR', template_key: 'sunum_siparis', is_active: false })
      template = { ...body, id: 3 }
      return json(template)
    }
    if (url.pathname === templates + '/3/preview' && method === 'POST') {
      expect(body).toEqual({ variables: { siparis_no: 'SIP-1', ad: 'Deneme' } })
      return json({ title: 'Sipariş SIP-1', body: 'Merhaba Deneme, tutar $5.' })
    }
    throw new Error(method + ' ' + url.pathname)
  })

  render(<KampanyaBildirimYonetimi token="admin-test" />)
  await screen.findByText('Kampanya bulunamadı.')
  fireEvent.click(screen.getByRole('button', { name: 'Bildirim Şablonları' }))
  await screen.findByText('Bildirim şablonu bulunamadı.')
  fireEvent.click(screen.getByRole('button', { name: 'Yeni şablon' }))
  fireEvent.change(screen.getByLabelText('Şablon anahtarı'), { target: { value: 'sunum_siparis' } })
  fireEvent.change(screen.getByLabelText('Başlık'), { target: { value: 'Sipariş $siparis_no' } })
  fireEvent.change(screen.getByLabelText('Mesaj'), { target: { value: 'Merhaba ${ad}, tutar $$5.' } })
  fireEvent.click(screen.getByRole('button', { name: 'Pasif şablon oluştur' }))
  await screen.findByRole('cell', { name: 'Pasif' })

  fireEvent.click(screen.getByRole('button', { name: 'Önizle' }))
  fireEvent.change(screen.getByLabelText('siparis_no'), { target: { value: 'SIP-1' } })
  fireEvent.change(screen.getByLabelText('ad'), { target: { value: 'Deneme' } })
  fireEvent.click(screen.getByRole('button', { name: 'Önizlemeyi oluştur' }))
  const result = within(await screen.findByRole('article', { name: 'Önizleme sonucu' }))
  expect(result.getByRole('heading', { name: 'Sipariş SIP-1' })).toBeTruthy()
  expect(result.getByText('Merhaba Deneme, tutar $5.')).toBeTruthy()
})
