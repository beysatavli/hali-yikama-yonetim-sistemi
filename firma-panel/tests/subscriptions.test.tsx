import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import FirmaAbonelikleri from '../src/FirmaAbonelikleri'

afterEach(() => vi.unstubAllGlobals())

it('firma sahibi ücretsiz planı başlatır ve dönem sonunda iptal edebilir', async () => {
  const ends = '2027-01-01T00:00:00+03:00'
  const subscription = {
    id: 6, plan_name_snapshot: 'Basic', billing_interval: 'monthly', amount_per_period: '0.00', currency: 'TRY',
    status: 'active', cancel_at_period_end: false, current_period_ends_at: ends,
  }
  let selected: typeof subscription | null = null
  const fetch = vi.fn((address: string, options: RequestInit) => {
    const url = new URL(address)
    switch (url.pathname) {
      case '/api/vendors/2/subscription-usage':
        return Response.json({
          plan_name: selected?.plan_name_snapshot ?? null, active_staff_count: 2, max_staff_count: 3,
          monthly_order_count: 8, max_monthly_orders: 20, order_window_ends_at: ends, sponsored_listing: false,
        })
      case '/api/vendors/2/subscription-plans':
        return Response.json({ items: [{
          id: 3, name: 'Basic', monthly_price: '0.00', annual_price: null,
          trial_days: 0, max_staff_count: 3, max_monthly_orders: 20, sponsored_listing: false, description: null,
        }], has_more: false })
      case '/api/vendors/2/subscriptions':
        if (options.method === 'POST') {
          expect(JSON.parse(String(options.body))).toEqual({ plan_id: 3, billing_interval: 'monthly' })
          selected = subscription
          return Response.json(selected, { status: 201 })
        }
        return Response.json({ items: selected ? [selected] : [], has_more: false })
      case '/api/vendors/2/subscriptions/6/cancel':
        expect(JSON.parse(String(options.body))).toEqual({ at_period_end: true })
        selected = { ...subscription, cancel_at_period_end: true }
        return Response.json(selected)
      default: throw new Error(url.pathname)
    }
  })
  vi.stubGlobal('fetch', fetch)

  const props = { vendorId: 2, token: 'vendor-test' }
  const { rerender } = render(<FirmaAbonelikleri {...props} canManage={false} />)
  expect(await screen.findByText('8 / 20')).toBeTruthy()
  expect(screen.queryByRole('button', { name: 'Aylık Ücretsiz başlat' })).toBeNull()
  rerender(<FirmaAbonelikleri {...props} canManage />)
  const start = await screen.findByRole('button', { name: 'Aylık Ücretsiz başlat' })
  await waitFor(() => expect((start as HTMLButtonElement).disabled).toBe(false))
  fireEvent.click(start)
  fireEvent.click(await screen.findByRole('button', { name: 'İptal seçenekleri' }))
  fireEvent.click(screen.getByRole('button', { name: 'Dönem sonunda iptal et' }))
  expect(await screen.findByText('Dönem sonunda sona erecek.')).toBeTruthy()
})
