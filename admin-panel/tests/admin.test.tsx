import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import GirisEkrani from '../src/GirisEkrani'
import FirmaYonetimi from '../src/FirmaYonetimi'
import { API_URL } from '../src/api'

const response = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
afterEach(() => vi.unstubAllGlobals())

it('firma hesabını admin oturumu olarak kabul etmez', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response({ access_token: 'vendor', user: { roles: ['vendor_owner'] } })))
  const login = vi.fn()
  render(<GirisEkrani onLogin={login} />)
  fireEvent.change(screen.getByLabelText('Telefon Numarası'), { target: { value: '5554000001' } })
  fireEvent.change(screen.getByLabelText('Şifre'), { target: { value: 'demo-password' } })
  fireEvent.click(screen.getByRole('button', { name: 'Giriş Yap' }))
  expect((await screen.findByRole('alert')).textContent).toContain('erişemez')
  expect(login).not.toHaveBeenCalled()
})

it('geçerli admin girişinde token döndürür', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response({ access_token: 'admin', user: { roles: ['admin'] } })))
  const login = vi.fn()
  render(<GirisEkrani onLogin={login} />)
  fireEvent.change(screen.getByLabelText('Telefon Numarası'), { target: { value: '5554000001' } })
  fireEvent.change(screen.getByLabelText('Şifre'), { target: { value: 'demo-password' } })
  fireEvent.click(screen.getByRole('button', { name: 'Giriş Yap' }))
  await waitFor(() => expect(login).toHaveBeenCalledWith('admin'))
})

it('bekleyen başvuruları korumalı listeden alır, onay isteğine token ekler', async () => {
  const fetch = vi.fn().mockResolvedValueOnce(response([{ id: 7, company_name: 'Bekleyen Firma', phone_number: '5554000001', status: 'pending' }]))
    .mockResolvedValueOnce(response({ id: 7, status: 'approved' }))
  vi.stubGlobal('fetch', fetch)
  render(<FirmaYonetimi token="admin-token" />)
  const button = await screen.findByRole('button', { name: 'Onayla' })
  fireEvent.click(button)
  await waitFor(() => expect(fetch).toHaveBeenCalledTimes(2))
  expect(fetch.mock.calls[0][0]).toBe(`${API_URL}/api/vendors/admin`)
  const [url, options] = fetch.mock.calls[1]
  expect(url).toBe(`${API_URL}/api/vendors/7/review`)
  expect(options.headers.Authorization).toBe('Bearer admin-token')
  expect(JSON.parse(options.body).status).toBe('approved')
  await waitFor(() => expect(within(screen.getByRole('row', { name: /Bekleyen Firma/ })).getByText('Onaylandı')).toBeTruthy())
})

it('reddedilen onayı başarılı olarak yansıtmaz', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(response([{ id: 7, company_name: 'Bekleyen Firma', phone_number: '5554000001', status: 'pending' }]))
    .mockResolvedValueOnce(response({ detail: 'Bu başvuru artık beklemede değil.' }, 409)))
  render(<FirmaYonetimi token="admin" />)
  fireEvent.click(await screen.findByRole('button', { name: 'Onayla' }))
  expect((await screen.findByRole('alert')).textContent).toContain('artık beklemede değil')
  expect(within(screen.getByRole('row', { name: /Bekleyen Firma/ })).getByText('Beklemede')).toBeTruthy()
})
