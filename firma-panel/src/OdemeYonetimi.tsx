import { useCallback, useState } from 'react'
import { LoadFeedback } from './OperationsFeedback'
import { useOperationsData } from './operationsApi'
import { api } from './pricingApi'

type Amount = { amount: string; currency: string }
type PaymentSummary = { attempt_count: number; verified_count: number; gross_collected: string; currency: string }
type Transaction = Amount & { id: number; order_number: string; customer_name: string; status: string; created_at: string }
type Payment = Transaction & { provider: string; paid_at: string | null }
type Refund = Transaction & { payment_id: number; refunded_at: string | null }
type Commission = {
  id: number; payment_id: number; order_id: number; gross_amount: string; commission_rate: string
  commission_amount: string; vendor_net_amount: string; currency: string; created_at: string
}
type Payout = Amount & { id: number; status: string; provider: string; requested_at: string; paid_at: string | null }
type FinanceRow = Payment | Refund | Commission | Payout
type FinancePage = { items: FinanceRow[]; has_more: boolean; summary?: PaymentSummary }

const tabs = {
  payments: 'Ödemeler', refunds: 'İadeler', commissions: 'Komisyonlar', payouts: 'Hakedişler',
}
type Tab = keyof typeof tabs

const processLabels = { pending: 'Bekliyor', processing: 'İşleniyor', failed: 'Başarısız', cancelled: 'İptal edildi' }
const statuses: Record<Tab, Record<string, string>> = {
  payments: { ...processLabels, verified: 'Doğrulandı', unverified: 'Doğrulanmadı' },
  refunds: { ...processLabels, succeeded: 'İade tamamlandı' },
  commissions: {},
  payouts: { ...processLabels, succeeded: 'Firmaya ödendi' },
}

const columns: Record<Tab, string[]> = {
  payments: ['Kayıt', 'Sipariş', 'Müşteri', 'Tutar', 'Durum', 'Sağlayıcı', 'Oluşturulma', 'Ödeme Tarihi'],
  refunds: ['Kayıt', 'Sipariş', 'Müşteri', 'Bağlı Ödeme', 'Tutar', 'Durum', 'Oluşturulma', 'İade Tarihi'],
  commissions: ['Ödeme Kaydı', 'Sipariş Kaydı', 'Brüt Tutar', 'Komisyon Oranı', 'Komisyon', 'Komisyon Sonrası Tutar', 'Oluşturulma'],
  payouts: ['Kayıt', 'Tutar', 'Durum', 'Sağlayıcı', 'Talep Tarihi', 'Ödeme Tarihi'],
}

const empty: Record<Tab, string> = {
  payments: 'Ödeme bulunamadı.', refunds: 'İade bulunamadı.',
  commissions: 'Komisyon kaydı bulunamadı.', payouts: 'Hakediş kaydı bulunamadı.',
}
const pageSize = 25
const dateOrDash = (value: string | null) => value === null ? '—' :
  new Date(value).toLocaleString('tr-TR', { timeZone: 'Europe/Istanbul' })
const providerName = (value: string) => value === 'demo_rehearsal' ? 'Demo' : value

function financeMoney(amount: string, currency: string) {
  // The API returns nonnegative decimal strings with up to two fractional digits.
  const [whole, fraction = ''] = amount.split('.')
  return new Intl.NumberFormat('tr-TR', { style: 'currency', currency, minimumFractionDigits: 2, maximumFractionDigits: 2 })
    .formatToParts(BigInt(whole))
    .map((part) => part.type === 'fraction' ? fraction.padEnd(2, '0') : part.value)
    .join('')
}

function FinanceCells({ row, labels }: { row: FinanceRow; labels: Record<string, string> }) {
  if ('gross_amount' in row) return <>
    <th scope="row">#{row.payment_id}</th><td>#{row.order_id}</td>
    <td>{financeMoney(row.gross_amount, row.currency)}</td>
    <td>%{Number(row.commission_rate).toLocaleString('tr-TR', { maximumFractionDigits: 2 })}</td>
    <td>{financeMoney(row.commission_amount, row.currency)}</td><td>{financeMoney(row.vendor_net_amount, row.currency)}</td>
    <td>{dateOrDash(row.created_at)}</td>
  </>

  const amount = financeMoney(row.amount, row.currency)
  const status = labels[row.status] ?? row.status
  if ('requested_at' in row) return <>
    <th scope="row">#{row.id}</th><td>{amount}</td><td>{status}</td><td>{providerName(row.provider)}</td>
    <td>{dateOrDash(row.requested_at)}</td><td>{dateOrDash(row.paid_at)}</td>
  </>

  return <>
    <th scope="row">#{row.id}</th><td>{row.order_number}</td><td>{row.customer_name}</td>
    {'refunded_at' in row && <td>#{row.payment_id}</td>}
    <td>{amount}</td><td>{status}</td>
    {'provider' in row && <td>{providerName(row.provider)}</td>}
    <td>{dateOrDash(row.created_at)}</td><td>{dateOrDash('refunded_at' in row ? row.refunded_at : row.paid_at)}</td>
  </>
}

function FinanceList({ tab, vendorId, token }: { tab: Tab; vendorId: number; token: string }) {
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('')
  const [offset, setOffset] = useState(0)
  const labels = statuses[tab]
  const searchable = tab === 'payments' || tab === 'refunds'
  const load = useCallback(() => {
    const qs = new URLSearchParams({ offset: String(offset), limit: String(pageSize) })
    if (query) qs.set('q', query)
    if (status) qs.set('status', status)
    return api<FinancePage>(`/api/vendors/${vendorId}/finance/${tab}?${qs}`, token)
  }, [tab, vendorId, token, offset, query, status])
  const records = useOperationsData(load)
  const summary = records.data?.summary

  return <>
    <form className="operation-tools" onSubmit={(event) => { event.preventDefault(); setQuery(search.trim()); setOffset(0) }}>
      {searchable && <label>Sipariş veya müşteri
        <input maxLength={100} value={search} onChange={(event) => setSearch(event.target.value)} />
      </label>}
      {tab !== 'commissions' && <label>Durum
        <select value={status} onChange={(event) => { setStatus(event.target.value); setOffset(0) }}>
          <option value="">Tümü</option>
          {Object.entries(labels).map(([code, label]) => <option key={code} value={code}>{label}</option>)}
        </select>
      </label>}
      {searchable && <button type="submit">Ara</button>}
      <button type="button" disabled={records.loading} onClick={records.reload}>Kayıtları yenile</button>
    </form>
    <LoadFeedback {...records} />
    {summary && <div className="stats-grid finance-summary" role="region" aria-label="Filtrelenen ödemelerin özeti">
      <div className="stat-card"><h3>Ödeme Denemesi</h3><p>{summary.attempt_count.toLocaleString('tr-TR')}</p></div>
      <div className="stat-card"><h3>Doğrulanan Ödeme</h3><p>{summary.verified_count.toLocaleString('tr-TR')}</p></div>
      <div className="stat-card"><h3>Brüt Tahsilat</h3><p>{financeMoney(summary.gross_collected, summary.currency)}</p></div>
    </div>}
    {records.data && <>
      {records.data.items.length === 0 ? <p>{empty[tab]}</p> : <div className="operation-table">
        <table aria-label={tabs[tab]}>
          <thead><tr>{columns[tab].map((column) => <th scope="col" key={column}>{column}</th>)}</tr></thead>
          <tbody>{records.data.items.map((row) => <tr key={row.id}><FinanceCells row={row} labels={labels} /></tr>)}</tbody>
        </table>
      </div>}
      <nav className="operation-tools" aria-label="Finans kayıtları sayfaları">
        <button disabled={offset === 0} onClick={() => setOffset(offset - pageSize)}>Önceki</button>
        <span>Sayfa {Math.floor(offset / pageSize) + 1}</span>
        <button disabled={!records.data.has_more} onClick={() => setOffset(offset + pageSize)}>Sonraki</button>
      </nav>
    </>}
  </>
}

export default function OdemeYonetimi({ vendorId, token }: { vendorId: number; token: string }) {
  const [tab, setTab] = useState<Tab>('payments')
  return <section className="content-card">
    <h2>Firma Finans Kayıtları</h2>
    <nav className="operation-tools" aria-label="Firma finans kayıtları">
      {(Object.keys(tabs) as Tab[]).map((key) => <button key={key} aria-pressed={key === tab}
        onClick={() => setTab(key)}>{tabs[key]}</button>)}
    </nav>
    <FinanceList key={vendorId + '-' + tab} tab={tab} vendorId={vendorId} token={token} />
  </section>
}
