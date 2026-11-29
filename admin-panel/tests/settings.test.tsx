import { fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import SistemAyarlari from '../src/SistemAyarlari'

afterEach(() => vi.unstubAllGlobals())

it('ayarlar gerçek firma tutarlarını ve rol listesini salt okunur gösterir', async () => {
  const fetch = vi.fn(async (url: string, options: RequestInit) => {
    expect(options.method).toBe('GET')
    expect(options.headers).toMatchObject({ Authorization: 'Bearer admin' })
    const data = url.includes('/api/admin/users')
      ? { role_options: [{ code: 'quality_control', name: 'Kalite Kontrol' }] }
      : [{ id: 12, company_name: 'Kayıtlı Firma', commission_rate: 7.25, minimum_order_amount: 325.5 }]
    return new Response(JSON.stringify(data))
  })
  vi.stubGlobal('fetch', fetch)
  render(<SistemAyarlari token="admin" />)
  const row = await screen.findByRole('row', { name: /Kayıtlı Firma/ })
  expect(within(row).getByText(/7,25/)).toBeTruthy()
  expect(within(row).getByText(/325,50/)).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Rol ve Yetkiler' }))
  expect(await screen.findByText('quality_control')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Platform Ayarları' }))
  expect(screen.getByText('Bakım modu')).toBeTruthy()
  expect(screen.queryByRole('checkbox')).toBeNull()
  expect(screen.queryByRole('button', { name: /kaydet/i })).toBeNull()
  expect(fetch).toHaveBeenCalledTimes(2)
})
