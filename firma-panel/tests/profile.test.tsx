import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import FirmaProfilAyarlari from '../src/FirmaProfilAyarlari'
import { API_URL } from '../src/api'

const profile = { company_name: 'Firma A', phone_number: '5554000001', email: null, description: null }
const response = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
afterEach(() => vi.unstubAllGlobals())

it('seçilen firmayı okur, yalnızca desteklenen profil alanlarını kaydeder', async () => {
  const saved = { ...profile, company_name: 'Güncel Firma' }
  const fetch = vi.fn().mockResolvedValueOnce(response(profile)).mockResolvedValueOnce(response(saved))
  vi.stubGlobal('fetch', fetch)
  const onSaved = vi.fn()
  render(<FirmaProfilAyarlari token="demo" vendorId={12} onSaved={onSaved} />)
  fireEvent.change(await screen.findByLabelText('Firma adı'), { target: { value: 'Güncel Firma' } })
  fireEvent.click(screen.getByRole('button', { name: 'Firma Bilgilerini Kaydet' }))
  await waitFor(() => expect(onSaved).toHaveBeenCalledWith('Güncel Firma'))
  const [url, options] = fetch.mock.calls[1]
  expect(url).toBe(`${API_URL}/api/vendors/12/profile`)
  expect(options.headers.Authorization).toBe('Bearer demo')
  expect(JSON.parse(options.body)).toEqual(saved)
  expect(await screen.findByText('Firma bilgileri kaydedildi.')).toBeTruthy()
})

it('başarısız kayıtta başarı mesajı göstermez', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValueOnce(response(profile))
    .mockResolvedValueOnce(response({ detail: 'Yetkiniz yok.' }, 403)))
  const onSaved = vi.fn()
  render(<FirmaProfilAyarlari token="demo" vendorId={7} onSaved={onSaved} />)
  await screen.findByLabelText('Firma adı')
  fireEvent.click(screen.getByRole('button', { name: 'Firma Bilgilerini Kaydet' }))
  expect((await screen.findByRole('alert')).textContent).toContain('Yetkiniz yok')
  expect(onSaved).not.toHaveBeenCalled()
  expect(screen.queryByText('Firma bilgileri kaydedildi.')).toBeNull()
})
