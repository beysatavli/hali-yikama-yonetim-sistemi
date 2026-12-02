import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import HaliFiyatYonetimi from '../src/HaliFiyatYonetimi'
import { api, loadCategory } from '../src/pricingApi'

type Row = Record<string, unknown>
let rows: Record<string, Row[]>
let minimum: number
let failDelete: boolean
let failStatus: boolean
const reply = (body: unknown, status = 200) => new Response(status === 204 ? null : JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
let fetchMock: ReturnType<typeof vi.fn>
beforeEach(() => {
  rows = {
    carpets: [{ id: 21, catalog_id: 4, name: 'Yün', unit_price: 140, pricing_unit: 'per_sqm', is_active: true }],
    stains: [{ id: 31, catalog_id: 2, name: 'Çay', unit_price: 50, pricing_unit: 'per_stain', is_active: true }],
    extras: [{ id: 41, catalog_id: 3, name: 'Koku giderme', unit_price: 80, pricing_unit: 'per_carpet', is_active: true }],
    areas: [{ id: 51, district_id: 8, city_name: 'İstanbul', district_name: 'Kadıköy', pickup_fee: 20, delivery_fee: 30, return_fee: 10, is_active: true }],
  }
  minimum = 250; failDelete = false; failStatus = false
  vi.spyOn(window, 'confirm').mockReturnValue(true)
  fetchMock = vi.fn(async (url: string, options: RequestInit = {}) => {
    const p = new URL(url).pathname
    const method = options.method ?? 'GET'
    const body = options.body ? JSON.parse(String(options.body)) : {}
    if (p === '/api/vendors/7') return reply({ id: 7, company_name: 'Firma A', minimum_order_amount: minimum })
    if (p === '/api/vendors/7/minimum-order') { minimum = body.minimum_order_amount; return reply({ id: 7, minimum_order_amount: minimum }) }
    const catalog = {
      carpets: [{ id: 4, name: 'Yün' }, { id: 5, name: 'İpek' }],
      stains: [{ id: 2, name: 'Çay' }, { id: 6, name: 'Kahve' }],
      extras: [{ id: 3, name: 'Koku giderme' }, { id: 9, name: 'Dezenfeksiyon' }],
      areas: [{ id: 8, name: 'İstanbul / Kadıköy' }, { id: 10, name: 'İstanbul / Ataşehir' }],
    }
    if (p === '/api/vendor-service-areas/vendor/7/districts') return reply(catalog.areas)
    if (p === '/api/vendor-service-areas/vendor/7') return reply(rows.areas)
    const district = p.match(/^\/api\/vendor-service-areas\/vendor\/7\/district\/(\d+)$/)
    const area = p.match(/^\/api\/vendor-service-areas\/(\d+)$/)
    const tariff = p.match(/^\/api\/vendor-pricing\/7\/(carpets|stains|extras)(?:\/(\d+))?$/)
    const kind = (area || district ? 'areas' : tariff?.[1]) as keyof typeof catalog | undefined
    if (!kind) throw new Error(`Unexpected request ${method} ${p}`)
    if (method === 'GET') return reply({ catalog: catalog[kind], prices: rows[kind] })
    const id = Number(area?.[1] ?? tariff?.[2])
    if (method === 'DELETE') {
      if (failDelete) return reply({ detail: 'Kayıt kullanılıyor; pasifleştirin.' }, 409)
      rows[kind] = rows[kind].filter((r) => r.id !== id); return reply(null, 204)
    }
    if (method === 'POST' || method === 'PUT') {
      const catalogId = district ? Number(district[1]) : body.catalog_id
      const name = catalog[kind].find(item => item.id === catalogId)?.name
      const row = { id: 100, ...body, name, is_active: true,
        ...(district ? { district_id: catalogId, city_name: 'İstanbul', district_name: name?.split(' / ')[1] } : {}) }
      rows[kind].push(row); return reply(row, 201)
    }
    if (failStatus && 'is_active' in body) return reply({ detail: 'Yetki yok.' }, 403)
    const row = rows[kind].find((r) => r.id === id)!
    Object.assign(row, body)
    return reply(row)
  })
  vi.stubGlobal('fetch', fetchMock)
})

async function start(category = 'Halı Türleri') {
  const view = render(<HaliFiyatYonetimi token="test-session" vendorId={7} />)
  await waitFor(() => expect(screen.queryByText('Fiyatlar yükleniyor...')).toBeNull())
  if (category !== 'Halı Türleri') fireEvent.click(screen.getByRole('button', { name: category, exact: true }))
  return view
}

describe('fiyat ekranı', () => {
  it('fiyat ve aktiflik verilerini seçili firmadan alır; yenilemede pasif kalır', async () => {
    const view = await start()
    expect(screen.getByText('Yün')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Pasifleştir' }))
    await screen.findByText('Pasif')
    view.unmount(); await start()
    expect(screen.getByText('Pasif')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'Aktifleştir' }))
    await screen.findByText('Aktif')
    expect(fetchMock.mock.calls.some(([u]) => u.endsWith('/api/vendor-pricing/7/carpets'))).toBe(true)
    expect(fetchMock.mock.calls.some(([u]) => /\/vendor-pricing\/1\//.test(u))).toBe(false)
  })

  it.each(['Halı Türleri', 'Leke Çıkarma', 'Ek Hizmetler', 'Servis Ücretleri'])('%s silme işlemi kalıcı ve tekrar eklenebilir', async (category) => {
    const view = await start(category)
    fireEvent.click(screen.getByRole('button', { name: 'Sil', exact: true }))
    await screen.findByText('Fiyat kaydı silindi.')
    view.unmount(); await start(category)
    expect(screen.queryByRole('button', { name: 'Sil', exact: true })).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: '+ Yeni Fiyat Ekle' }))
    const dialog = within(screen.getByRole('dialog'))
    const selected = category === 'Halı Türleri' ? '4' : category === 'Leke Çıkarma' ? '2' : category === 'Ek Hizmetler' ? '3' : '8'
    fireEvent.change(dialog.getByLabelText('Hizmet / Bölge Adı'), { target: { value: selected } })
    if (category === 'Servis Ücretleri') {
      fireEvent.change(dialog.getByLabelText('Alış Ücreti (₺)'), { target: { value: '25' } })
      fireEvent.change(dialog.getByLabelText('Teslim Ücreti (₺)'), { target: { value: '45' } })
      fireEvent.change(dialog.getByLabelText('İade Ücreti (₺)'), { target: { value: '15' } })
    } else fireEvent.change(dialog.getByLabelText('Fiyat (₺)'), { target: { value: '180' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Kaydet', exact: true }))
    await screen.findByText('Fiyat kaydedildi.')
    expect(screen.getByRole('button', { name: 'Sil', exact: true })).toBeTruthy()
    if (category === 'Halı Türleri') {
      const call = fetchMock.mock.calls.find(([u, o]) => u.endsWith('/api/vendor-pricing/7/carpets') && o?.method === 'POST')!
      expect(JSON.parse(String(call[1].body)).catalog_id).toBe(4)
    }
  })

  it.each(['Halı Türleri', 'Leke Çıkarma', 'Ek Hizmetler', 'Servis Ücretleri'])('%s düzenleme ve durum kaydetme', async (category) => {
    await start(category)
    fireEvent.click(screen.getByRole('button', { name: 'Düzenle' }))
    const dialog = within(screen.getByRole('dialog'))
    if (category === 'Servis Ücretleri') {
      fireEvent.change(dialog.getByLabelText('İade Ücreti (₺)'), { target: { value: '99.50' } })
    } else fireEvent.change(dialog.getByLabelText('Fiyat (₺)'), { target: { value: '199.50' } })
    fireEvent.click(dialog.getByRole('button', { name: 'Kaydet', exact: true }))
    await screen.findByText('Fiyat kaydedildi.')
    const kind = category === 'Halı Türleri' ? 'carpets' : category === 'Leke Çıkarma' ? 'stains' : category === 'Ek Hizmetler' ? 'extras' : 'areas'
    expect(rows[kind][0][kind === 'areas' ? 'return_fee' : 'unit_price']).toBe(199.50 - (kind === 'areas' ? 100 : 0))
    fireEvent.click(screen.getByRole('button', { name: 'Pasifleştir' }))
    await screen.findByText('Pasif')
    expect(rows[kind][0].is_active).toBe(false)
  })

  it('silme ve durum isteği hatasında satırı korur', async () => {
    await start(); failDelete = true
    fireEvent.click(screen.getByRole('button', { name: 'Sil', exact: true }))
    await screen.findByText('Kayıt kullanılıyor; pasifleştirin.')
    expect(screen.getByText('Yün')).toBeTruthy()
    failStatus = true
    fireEvent.click(screen.getByRole('button', { name: 'Pasifleştir' }))
    await screen.findByText('Yetki yok.')
    expect(screen.getByText('Aktif')).toBeTruthy()
  })

  it('minimum tutarı kaydeder ve yeniden yükler; hatalı değer göndermez', async () => {
    const view = await start()
    const input = screen.getByLabelText('Minimum sipariş tutarı')
    fireEvent.change(input, { target: { value: '-1' } })
    fireEvent.click(screen.getByRole('button', { name: 'Minimum Tutarı Kaydet' }))
    expect(await screen.findByText('Geçerli minimum sipariş tutarı girin.')).toBeTruthy()
    expect(minimum).toBe(250)
    fireEvent.change(input, { target: { value: '350.75' } })
    fireEvent.click(screen.getByRole('button', { name: 'Minimum Tutarı Kaydet' }))
    await screen.findByText('Minimum sipariş tutarı kaydedildi.')
    view.unmount(); await start()
    expect((screen.getByLabelText('Minimum sipariş tutarı') as HTMLInputElement).value).toBe('350.75')
  })

  it('oturum ve listeleme hatalarını bildirir, demo kayıt göstermez', async () => {
    fetchMock.mockImplementation(async () => reply({ detail: 'expired' }, 401))
    await start()
    expect(await screen.findByRole('alert')).toBeTruthy()
    expect(screen.queryByText('Yün')).toBeNull()
    expect((screen.getByRole('button', { name: '+ Yeni Fiyat Ekle' }) as HTMLButtonElement).disabled).toBe(true)
  })

  it('204 JSON ayrıştırmaz; API hata mesajını korur', async () => {
    fetchMock.mockImplementationOnce(async () => reply(null, 204))
    expect(await api('/test', 'test-session', 'DELETE')).toBeUndefined()
    fetchMock.mockImplementationOnce(async () => reply({ detail: 'Çakışma' }, 409))
    await expect(api('/test', 'test-session')).rejects.toThrow('Çakışma')
    const result = await loadCategory('test-session', 7, 'Servis Ücretleri')
    expect(result.rows[0].return_fee).toBe(10)
  })
})

it.each([[409, /çakışıyor/], [503, /geçici olarak/]])('HTTP %s yanıtını anlaşılır biçimde bildirir', async (status, expected) => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(null, { status })))
  await expect(api('/api/platform/settings', '')).rejects.toThrow(expected)
})
