import { useState } from 'react'
import { LoadState } from './AdminListControls'
import { money, useAdminData } from './adminData'

type Period = 'weekly' | 'monthly' | 'yearly'
type Report = {
  start_date: string; end_date_exclusive: string; order_count: number; delivered_order_count: number
  verified_gross_collected: string; currency: string
  buckets: { start_date: string; end_date_exclusive: string; order_count: number }[]
  vendors: { vendor_id: number; vendor_name: string; order_count: number; delivered_order_count: number }[]
}

const calendarDate = (date: string) => new Date(date + 'T00:00:00Z').toLocaleDateString('tr-TR', { timeZone: 'UTC' })
const dateRange = (start: string, exclusiveEnd: string) => {
  const last = new Date(exclusiveEnd + 'T00:00:00Z')
  last.setUTCDate(last.getUTCDate() - 1)
  return calendarDate(start) + ' – ' + last.toLocaleDateString('tr-TR', { timeZone: 'UTC' })
}

export default function Raporlar({ token }: { token: string }) {
  const [period, setPeriod] = useState<Period>('monthly')
  const result = useAdminData<Report>('/api/admin/reports?period=' + period, token)
  const report = result.data
  const high = Math.max(1, ...(report?.buckets.map((bucket) => bucket.order_count) ?? []))
  return <section className="content-card">
    <h2>Raporlar ve Analitik</h2>
    <div className="api-controls"><label>Rapor Dönemi
      <select value={period} onChange={(event) => setPeriod(event.target.value as Period)}>
        <option value="weekly">Haftalık</option><option value="monthly">Aylık</option><option value="yearly">Yıllık</option>
      </select>
    </label></div>
    <LoadState {...result} retry={result.reload} />
    {report && <>
      <p>{dateRange(report.start_date, report.end_date_exclusive)}</p>
      <div className="stats-grid">
        <div className="stat-card"><h3>Sipariş</h3><p>{report.order_count}</p></div>
        <div className="stat-card"><h3>Teslim Edilen</h3><p>{report.delivered_order_count}</p></div>
        <div className="stat-card"><h3>Doğrulanmış Brüt Tahsilat</h3><p>{money(report.verified_gross_collected, report.currency)}</p></div>
      </div>
      <h3>Döneme Göre Sipariş</h3>
      <div className="api-table"><table>
        <thead><tr><th scope="col">Tarih Aralığı</th><th scope="col">Sipariş Adedi</th></tr></thead>
        <tbody>{report.buckets.map((bucket) => <tr key={bucket.start_date}>
          <th scope="row">{dateRange(bucket.start_date, bucket.end_date_exclusive)}</th>
          <td><meter min={0} max={high} value={bucket.order_count} aria-hidden="true" /> {bucket.order_count}</td>
        </tr>)}</tbody>
      </table></div>
      <h3>Firma Performansı</h3>
      {report.vendors.length === 0 ? <p>Bu dönemde firma siparişi bulunamadı.</p> : <div className="api-table"><table>
        <thead><tr><th scope="col">Firma</th><th scope="col">Sipariş</th><th scope="col">Teslim Edilen</th></tr></thead>
        <tbody>{report.vendors.map((vendor) => <tr key={vendor.vendor_id}>
          <th scope="row">{vendor.vendor_name}</th><td>{vendor.order_count}</td><td>{vendor.delivered_order_count}</td>
        </tr>)}</tbody>
      </table></div>}
    </>}
  </section>
}
