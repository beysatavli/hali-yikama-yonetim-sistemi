import { fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import AbonelikYonetimi from '../src/AbonelikYonetimi'

afterEach(() => vi.unstubAllGlobals())

it('yönetici paketi limitleriyle oluşturur ve durumunu değiştirir', async () => {
  const path = '/api/admin/subscription-plans'
  let plans: Record<string, unknown>[] = []
  const fetch = vi.fn((address: string, options: RequestInit) => {
    const url = new URL(address)
    if (url.pathname === path && options.method === 'POST') {
      plans = [{ ...JSON.parse(String(options.body)), id: 7, is_active: true }]
      return Response.json(plans[0], { status: 201 })
    }
    if (url.pathname === path + '/7/status' && options.method === 'PATCH') {
      plans = [{ ...plans[0], ...JSON.parse(String(options.body)) }]
      return Response.json(plans[0])
    }
    if (url.pathname === path) return Response.json({ items: plans, has_more: false })
    throw new Error(url.pathname)
  })
  vi.stubGlobal('fetch', fetch)

  render(<AbonelikYonetimi token="admin-test" />)
  fireEvent.click(screen.getByRole('button', { name: 'Yeni paket' }))
  for (const [label, value] of [
    ['Paket kodu', 'basic'], ['Paket adı', 'Basic'], ['Aylık ücret (TL)', '0'],
    ['Aktif personel limiti', '3'], ['Aylık sipariş limiti', '20'],
  ]) fireEvent.change(screen.getByLabelText(label), { target: { value } })
  fireEvent.click(screen.getByRole('button', { name: 'Kaydet' }))

  expect(await screen.findByRole('rowheader', { name: 'Basic' })).toBeTruthy()
  expect(plans[0]).toMatchObject({
    monthly_price: '0', annual_price: null, max_staff_count: 3, max_monthly_orders: 20,
  })
  fireEvent.click(screen.getByRole('button', { name: 'Pasife al' }))
  expect(await screen.findByRole('cell', { name: 'Pasif' })).toBeTruthy()
})
