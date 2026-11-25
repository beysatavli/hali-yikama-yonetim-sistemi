import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import App from '../src/App'

vi.mock('../src/GirisEkrani', () => ({ default: ({ onGirisBasarili }: { onGirisBasarili: (v: unknown) => void }) =>
  <button onClick={() => onGirisBasarili({
    access_token: 'courier-session', user: { id: 3, full_name: 'Demo Kurye', roles: ['customer', 'courier'] },
  })}>Kurye Girişi</button> }))

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })
afterEach(() => vi.unstubAllGlobals())

it('kurye kendi görevine girer, geçerli kanıt olmadan tamamlayamaz ve sunucu kaydından sonra tamamlar', async () => {
  const task = { id: 23, appointment_id: 41, vendor_id: 7, staff_id: 15, status: 'in_progress' }
  const start = '2026-11-25T12:00:00+03:00'
  const end = '2026-11-25T14:00:00+03:00'
  const payload = 'hali-yikama:delivery-qr:simulated-signed-value'
  let rejectProof = true
  const fetch = vi.fn((url: string, opts: RequestInit) => {
    expect((opts.headers as Record<string, string>).Authorization).toBe('Bearer courier-session')
    const path = new URL(url).pathname
    if (path === '/api/vendor-staff/me') return json([7, 9].map((vendor_id) => ({
      id: vendor_id + 8, vendor_id, is_active: true, left_at: null, roles: [{ role_code: 'courier', revoked_at: null }],
    })))
    if (path === '/api/transport-tasks/vendor/9') return json({ detail: 'Firma askıda.' }, 403)
    if (path === '/api/transport-tasks/vendor/7') return json([task, { ...task, id: 24, staff_id: 16 }])
    if (path.endsWith('/context')) return json({
      order_number: 'SIP-TESLIM', appointment_type: 'delivery', starts_at: start, ends_at: end,
      order_item_count: 1, can_record_delivery: true, can_record_return: false, address: { city_name: 'İstanbul' },
    })
    if (path.endsWith('/delivery-confirmations')) {
      if (opts.method === 'GET') return json([])
      expect(JSON.parse(opts.body as string)).toEqual({ qr_payload: payload })
      return rejectProof ? json({ detail: 'QR kodunun süresi doldu.' }, 409) : json({ id: 1, order_item_id: 8 }, 201)
    }
    if (path.endsWith('/status')) {
      expect(JSON.parse(opts.body as string)).toEqual({ status: 'completed' })
      return json({ ...task, status: 'completed' })
    }
    throw new Error('Unexpected ' + path)
  })
  vi.stubGlobal('fetch', fetch)
  render(<App />)
  fireEvent.click(screen.getByText('Kurye Girişi'))
  fireEvent.click(await screen.findByRole('button', { name: /Görev #23/ }))
  expect(screen.queryByRole('button', { name: /Görev #24/ })).toBeNull()
  await screen.findByText('0 / 1 halı için QR onayı kaydedildi.')
  const complete = screen.getByRole('button', { name: 'Görevi Tamamla' }) as HTMLButtonElement
  expect(complete.disabled).toBe(true)
  fireEvent.change(screen.getByLabelText('Teslim QR kodu'), { target: { value: payload } })
  fireEvent.click(screen.getByRole('button', { name: 'QR Onayını Kaydet' }))
  expect((await screen.findByRole('alert')).textContent).toBe('QR kodunun süresi doldu.')
  expect(complete.disabled).toBe(true)
  rejectProof = false
  fireEvent.click(screen.getByRole('button', { name: 'QR Onayını Kaydet' }))
  await screen.findByText('1 / 1 halı için QR onayı kaydedildi.')
  await waitFor(() => expect(complete.disabled).toBe(false))
  fireEvent.click(complete)
  await screen.findByRole('button', { name: /Görev #23 · Tamamlandı/ })
})
