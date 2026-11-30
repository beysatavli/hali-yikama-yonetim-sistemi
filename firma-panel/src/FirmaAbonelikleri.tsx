import { useCallback, useState } from 'react'
import { ActionFeedback, LoadFeedback } from './OperationsFeedback'
import { api } from './pricingApi'
import { useOperation, useOperationsData } from './operationsApi'

type BillingInterval = 'monthly' | 'annual'
type Page<T> = { items: T[]; has_more: boolean }
type Plan = {
  id: number; name: string; description: string | null; monthly_price: string | null; annual_price: string | null
  trial_days: number; max_staff_count: number | null; max_monthly_orders: number | null; sponsored_listing: boolean
}
type Subscription = {
  id: number; plan_name_snapshot: string; billing_interval: BillingInterval; amount_per_period: string; currency: string
  status: keyof typeof statusLabels; current_period_ends_at: string; cancel_at_period_end: boolean
}
type Usage = {
  plan_name: string | null; active_staff_count: number; max_staff_count: number | null
  monthly_order_count: number; max_monthly_orders: number | null; order_window_ends_at: string; sponsored_listing: boolean
}

const statusLabels = {
  trialing: 'Deneme', active: 'Aktif', past_due: 'Ödeme bekliyor', cancelled: 'İptal edildi', expired: 'Süresi doldu',
}
const intervalLabels = { monthly: 'Aylık', annual: 'Yıllık' }
const pageSize = 25
const pageQuery = (offset: number) => '?limit=' + pageSize + '&offset=' + offset
const money = (value: string, currency = 'TRY') => Number(value).toLocaleString('tr-TR', { style: 'currency', currency })
const dateTime = (value: string) => new Date(value).toLocaleString('tr-TR', {
  timeZone: 'Europe/Istanbul', dateStyle: 'medium', timeStyle: 'short',
})
const quota = (value: number | null) => value === null ? 'Sınırsız' : value

function Pages({ offset, more, change }: { offset: number; more: boolean; change: (offset: number) => void }) {
  if (offset === 0 && !more) return null
  return <nav className="api-controls" aria-label="Sayfalar">
    <button disabled={!offset} onClick={() => change(Math.max(0, offset - pageSize))}>Önceki</button>
    <button disabled={!more} onClick={() => change(offset + pageSize)}>Sonraki</button>
  </nav>
}

export default function FirmaAbonelikleri({ vendorId, token, canManage }: { vendorId: number; token: string; canManage: boolean }) {
  const path = '/api/vendors/' + vendorId
  const [planOffset, setPlanOffset] = useState(0)
  const [historyOffset, setHistoryOffset] = useState(0)
  const [cancelId, setCancelId] = useState<number | null>(null)
  const loadUsage = useCallback(() => api<Usage>(path + '/subscription-usage', token), [path, token])
  const loadPlans = useCallback(() => api<Page<Plan>>(path + '/subscription-plans' + pageQuery(planOffset), token),
    [path, token, planOffset])
  const loadHistory = useCallback(() => api<Page<Subscription>>(path + '/subscriptions' + pageQuery(historyOffset), token),
    [path, token, historyOffset])
  const usage = useOperationsData(loadUsage)
  const plans = useOperationsData(loadPlans)
  const history = useOperationsData(loadHistory)
  const action = useOperation(() => { usage.reload(); history.reload() })

  return <>
    <section className="content-card">
      <h2>Abonelik ve Kullanım</h2>
      <LoadFeedback {...usage} />
      {usage.error && <button onClick={usage.reload}>Kullanımı yeniden yükle</button>}
      {usage.data && <dl className="operation-details">
        <dt>Etkin paket</dt><dd>{usage.data.plan_name ?? 'Etkin paket yok'}</dd>
        <dt>Aktif personel</dt><dd>{usage.data.active_staff_count} / {quota(usage.data.max_staff_count)}</dd>
        <dt>Bu ay oluşturulan sipariş</dt><dd>{usage.data.monthly_order_count} / {quota(usage.data.max_monthly_orders)}</dd>
        <dt>Sipariş sayacı yenilenir</dt><dd>{dateTime(usage.data.order_window_ends_at)}</dd>
        <dt>Sponsorlu görünürlük</dt><dd>{usage.data.sponsored_listing ? 'Etkin' : 'Kapalı'}</dd>
      </dl>}
      <ActionFeedback error={action.error} message={action.message} />
    </section>
    <section className="content-card">
      <h2>Paketler</h2>
      {!canManage && <p>Paket başlatma ve iptal işlemlerini firma sahibi yapabilir.</p>}
      <LoadFeedback {...plans} />
      {plans.error && <button onClick={plans.reload}>Paketleri yeniden yükle</button>}
      {plans.data?.items.length === 0 && <p>Etkin paket bulunamadı.</p>}
      {plans.data?.items.map(plan => <article key={plan.id} className="operation-form">
        <h3>{plan.name}</h3>
        {plan.description && <p>{plan.description}</p>}
        <p>Aktif personel {quota(plan.max_staff_count)} · Aylık sipariş {quota(plan.max_monthly_orders)}
          {plan.sponsored_listing && ' · Sponsorlu görünürlük'}</p>
        <div className="api-controls">
          {(['monthly', 'annual'] as const).map(interval => {
            const price = interval === 'monthly' ? plan.monthly_price : plan.annual_price
            if (price === null) return null
            const startLabel = Number(price) === 0 ? 'Ücretsiz başlat' : plan.trial_days > 0 ? plan.trial_days + ' gün dene' : null
            return <div key={interval}>
              <p>{intervalLabels[interval]} · {money(price)}</p>
              {canManage && startLabel && <button disabled={action.busy || !usage.data || usage.data.plan_name !== null}
                onClick={() => void action.run(() => api(path + '/subscriptions', token, 'POST', {
                  plan_id: plan.id, billing_interval: interval,
                }), 'Abonelik başlatıldı.', () => setHistoryOffset(0))}>{intervalLabels[interval]} {startLabel}</button>}
              {startLabel === null && <p>Ücretli abonelik için tahsilat bağlantısı bekleniyor.</p>}
            </div>
          })}
        </div>
      </article>)}
      {plans.data && <Pages offset={planOffset} more={plans.data.has_more} change={setPlanOffset} />}
    </section>
    <section className="content-card">
      <h2>Abonelik Geçmişi</h2>
      <LoadFeedback {...history} />
      {history.error && <button onClick={history.reload}>Geçmişi yeniden yükle</button>}
      {history.data?.items.length === 0 && <p>Abonelik kaydı bulunamadı.</p>}
      {history.data?.items.map(row => <article className="operation-form" key={row.id}>
        <h3>{row.plan_name_snapshot} · {statusLabels[row.status]}</h3>
        <p>{intervalLabels[row.billing_interval]} · {money(row.amount_per_period, row.currency)} · Dönem sonu {dateTime(row.current_period_ends_at)}</p>
        {row.cancel_at_period_end && <p>Dönem sonunda sona erecek.</p>}
        {canManage && (row.status === 'trialing' || (row.status === 'active' && Number(row.amount_per_period) === 0)) &&
          (cancelId === row.id ? <div className="api-controls">
            {!row.cancel_at_period_end && <button disabled={action.busy} onClick={() => void action.run(
              () => api(path + '/subscriptions/' + row.id + '/cancel', token, 'POST', { at_period_end: true }),
              'Dönem sonu iptali planlandı.', () => setCancelId(null),
            )}>Dönem sonunda iptal et</button>}
            <button disabled={action.busy} onClick={() => void action.run(
              () => api(path + '/subscriptions/' + row.id + '/cancel', token, 'POST', { at_period_end: false }),
              'Abonelik iptal edildi.', () => setCancelId(null),
            )}>Hemen iptal et</button>
            <button disabled={action.busy} onClick={() => setCancelId(null)}>Vazgeç</button>
          </div> : <button disabled={action.busy} onClick={() => setCancelId(row.id)}>İptal seçenekleri</button>)}
      </article>)}
      {history.data && <Pages offset={historyOffset} more={history.data.has_more} change={setHistoryOffset} />}
    </section>
  </>
}
