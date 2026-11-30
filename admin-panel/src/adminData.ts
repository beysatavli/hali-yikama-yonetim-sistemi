import { useEffect, useState } from 'react'
import { request } from './api'

export type Page<T> = { items: T[]; has_more: boolean }
export const pageSize = 25

export function pagePath(path: string, offset: number, filters: Record<string, string> = {}) {
  const query = new URLSearchParams({ offset: String(offset), limit: String(pageSize) })
  for (const [key, value] of Object.entries(filters)) {
    if (value) query.set(key, value)
  }
  return path + '?' + query.toString()
}

export function useAdminData<T>(path: string | null, token: string) {
  const [revision, setRevision] = useState(0)
  const [result, setResult] = useState<{
    path: string; token: string; revision: number; data?: T; error?: string
  }>()
  useEffect(() => {
    if (path === null) return
    let active = true
    request<T>(path, token).then(
      (data) => { if (active) setResult({ path, token, revision, data }) },
      (error: unknown) => { if (active) setResult({ path, token, revision, error: errorMessage(error) }) },
    )
    return () => { active = false }
  }, [path, token, revision])
  const current = result?.path === path && result.token === token && result.revision === revision ? result : undefined
  return { data: current?.data, error: current?.error, loading: path !== null && !current, reload: () => setRevision((value) => value + 1) }
}

export const errorMessage = (error: unknown) =>
  error instanceof Error ? error.message : 'İşlem tamamlanamadı.'

export const dateTime = (value: string) => new Date(value).toLocaleString('tr-TR', { timeZone: 'Europe/Istanbul' })

export function money(value: string | number | null, currency = 'TRY') {
  return value === null ? '—' : Number(value).toLocaleString('tr-TR', { style: 'currency', currency })
}

export const orderLabels: Record<string, string> = {
  pending: 'Talep Alındı', pickup_scheduled: 'Alım Planlandı', picked_up: 'Teslim Alındı',
  at_facility: 'Tesiste', under_inspection: 'Fiziksel Kontrol', awaiting_price_approval: 'Teklif Onayı Bekleniyor',
  price_rejected: 'Fiyat Reddedildi', return_scheduled: 'Geri Teslim Planlandı', returning: 'Geri Teslim Yolunda',
  returned: 'Geri Teslim Edildi', awaiting_payment: 'Ödeme Bekleniyor', paid: 'Ödendi', washing: 'Yıkamada',
  stain_treatment: 'Leke İşleminde', washed: 'Yıkandı', drying: 'Kurutmada', quality_control: 'Kalite Kontrol',
  rework: 'Yeniden İşlem', packaged: 'Paketlendi', ready_for_delivery: 'Teslime Hazır', out_for_delivery: 'Dağıtımda',
  delivered: 'Teslim Edildi', cancelled: 'İptal Edildi',
}

export function useAdminAction() {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  function reset() {
    setError('')
    setNotice('')
  }

  async function run(action: () => Promise<void>, message?: string) {
    if (busy) return
    reset()
    setBusy(true)
    try {
      await action()
      if (message) setNotice(message)
    } catch (failure) {
      setError(errorMessage(failure))
    } finally {
      setBusy(false)
    }
  }

  return { busy, error, notice, reset, run }
}
