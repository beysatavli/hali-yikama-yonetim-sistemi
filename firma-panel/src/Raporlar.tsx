import { useCallback, useState, type FormEvent } from 'react'
import { financeMoney } from './financeFormatting'
import { LoadFeedback } from './OperationsFeedback'
import { durumEtiketleri } from './orderStatus'
import { useOperationsData } from './operationsApi'
import { api } from './pricingApi'

type Preset = 'weekly' | 'monthly' | 'yearly'
type Period = Preset | 'custom'
type Query = { period: Preset } | { period: 'custom'; start_date: string; end_date: string }
type Bucket = {
  start_date: string
  end_date_exclusive: string
  order_count: number
  delivered_order_count: number
  verified_gross_collected: string
}
type Report = Bucket & {
  commission_amount: string
  refunded_amount: string
  paid_out_amount: string
  currency: string
  buckets: Bucket[]
}

const daysInMilliseconds = 86400000
const dateFormat = new Intl.DateTimeFormat('tr-TR', { dateStyle: 'medium', timeZone: 'UTC' })
const dateRange = (start: string, exclusiveEnd: string) => {
  const first = Date.parse(start + 'T00:00:00Z')
  const last = Date.parse(exclusiveEnd + 'T00:00:00Z') - daysInMilliseconds
  return first === last ? dateFormat.format(first) : dateFormat.format(first) + ' – ' + dateFormat.format(last)
}

export default function Raporlar({ vendorId, token }: { vendorId: number; token: string }) {
  const [period, setPeriod] = useState<Period>('monthly')
  const [query, setQuery] = useState<Query | null>({ period: 'monthly' })
  const [start, setStart] = useState('')
  const [end, setEnd] = useState('')
  const [status, setStatus] = useState('')
  const [dateError, setDateError] = useState('')
  const load = useCallback(() => {
    if (!query) return Promise.resolve(null)
    const params = new URLSearchParams(query)
    if (status) params.set('status', status)
    return api<Report>(`/api/vendors/${vendorId}/finance/report?${params}`, token)
  }, [query, vendorId, token, status])
  const result = useOperationsData(load)
  const report = result.data

  function applyRange(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const distance = (Date.parse(end) - Date.parse(start)) / daysInMilliseconds
    if (!start || !end || !Number.isFinite(distance) || distance < 0 || distance > 365) {
      setDateError('Başlangıç ve bitiş tarihleriyle en fazla 366 günlük bir aralık seçin.')
      return
    }
    setDateError('')
    setQuery({ period: 'custom', start_date: start, end_date: end })
  }

  return <section className="content-card">
    <h2>Firma Raporları</h2>
    <div className="operation-tools">
      <label>Rapor dönemi<select value={period} onChange={(event) => {
        const next = event.target.value as Period
        setPeriod(next)
        setDateError('')
        setQuery(next === 'custom' ? null : { period: next })
      }}>
        <option value="weekly">Haftalık</option><option value="monthly">Aylık</option>
        <option value="yearly">Yıllık</option><option value="custom">Özel tarih aralığı</option>
      </select></label>
      <label>Sipariş durumu<select value={status} onChange={(event) => setStatus(event.target.value)}>
        <option value="">Tümü</option>
        {Object.entries(durumEtiketleri).map(([code, label]) => <option key={code} value={code}>{label}</option>)}
      </select></label>
      {query && <button type="button" disabled={result.loading} onClick={result.reload}>Raporu yenile</button>}
    </div>
    {period === 'custom' && <form className="operation-tools" onSubmit={applyRange}>
      <label>Başlangıç tarihi<input type="date" required value={start} onChange={(event) => {
        setStart(event.target.value); setDateError('')
      }} /></label>
      <label>Bitiş tarihi<input type="date" required value={end} onChange={(event) => {
        setEnd(event.target.value); setDateError('')
      }} /></label>
      <button type="submit">Raporu getir</button>
    </form>}
    {dateError && <p role="alert">{dateError}</p>}
    {query && <LoadFeedback {...result} />}
    {report && <>
      <p>{dateRange(report.start_date, report.end_date_exclusive)} · İstanbul saati</p>
      <div className="stats-grid finance-summary" role="region" aria-label="Dönem özeti">
        {[
          ['Yeni Siparişler', report.order_count.toLocaleString('tr-TR')],
          ['Teslim Edilen Siparişler', report.delivered_order_count.toLocaleString('tr-TR')],
          ['Doğrulanmış Brüt Tahsilat', financeMoney(report.verified_gross_collected, report.currency)],
          ['Tahsilat Komisyonu', financeMoney(report.commission_amount, report.currency)],
          ['Tamamlanan İadeler', financeMoney(report.refunded_amount, report.currency)],
          ['Ödenen Hakedişler', financeMoney(report.paid_out_amount, report.currency)],
        ].map(([label, value]) => <div className="stat-card" key={label}><h3>{label}</h3><p>{value}</p></div>)}
      </div>
      <p>Siparişler açılış tarihine göre, finans kayıtları gerçekleşme tarihine göre sayılır. Durum filtresi sipariş adetlerine uygulanır. Teslim adedi, dönemde açılan siparişlerden teslim edilenleri gösterir.</p>
      <div className="operation-table">
        <table aria-label="Döneme göre sipariş ve tahsilat">
          <thead><tr><th scope="col">Tarih Aralığı</th><th scope="col">Yeni Siparişler</th>
            <th scope="col">Teslim Edilen</th><th scope="col">Brüt Tahsilat</th></tr></thead>
          <tbody>{report.buckets.map((bucket) => <tr key={bucket.start_date}>
            <th scope="row">{dateRange(bucket.start_date, bucket.end_date_exclusive)}</th>
            <td>{bucket.order_count}</td><td>{bucket.delivered_order_count}</td>
            <td>{financeMoney(bucket.verified_gross_collected, report.currency)}</td>
          </tr>)}</tbody>
        </table>
      </div>
    </>}
  </section>
}
