import { useState, type ReactNode } from 'react'
import { LoadState, PageNav } from './AdminListControls'
import { dateTime, pagePath, useAdminData, type Page } from './adminData'

type Transaction = {
  id: number; order_number: string; customer_name: string; vendor_name: string
  amount: string; currency: string; status: string; created_at: string
}
type Payment = Transaction & { provider: string; paid_at: string | null }
type Refund = Transaction & { payment_id: number; refunded_at: string | null }
type RefundDetail = Refund & { reason: string; provider: string; payment_amount: string }
type PaymentSummary = { attempt_count: number; verified_count: number; gross_collected: string; currency: string }
type FinancePage = Page<Payment | Refund> & { summary?: PaymentSummary }
type Commission = {
  id: number; payment_id: number; vendor_name: string; gross_amount: string; commission_rate: string
  commission_amount: string; vendor_net_amount: string; currency: string; created_at: string
}
type Payout = {
  id: number; vendor_name: string; amount: string; currency: string; status: string
  provider: string; requested_at: string; paid_at: string | null
}
type HistoryEntry = { id: number; old_status: string | null; new_status: string; changed_at: string }

const labels = {
  payments: 'Ödemeler', refunds: 'İadeler', commissions: 'Komisyonlar', payouts: 'Hakedişler',
}
type Tab = keyof typeof labels
type TransactionKind = 'payments' | 'refunds'

const processLabels: Record<string, string> = {
  pending: 'Bekliyor', processing: 'İşleniyor', failed: 'Başarısız', cancelled: 'İptal edildi',
}
const paymentLabels = { ...processLabels, verified: 'Doğrulandı', unverified: 'Doğrulanmadı' }
const refundLabels = { ...processLabels, succeeded: 'İade tamamlandı' }
const payoutLabels: Record<string, string> = { ...processLabels, succeeded: 'Firmaya ödendi' }
const paymentHistoryLabels = { ...processLabels, succeeded: 'Başarı durumu kaydedildi' }
const dateOrDash = (value: string | null) => value === null ? '—' : dateTime(value)

function financeMoney(amount: string, currency: string) {
  // Finance API amounts are nonnegative decimals with up to two fractional digits.
  const [whole, fraction = ''] = amount.split('.')
  return new Intl.NumberFormat('tr-TR', { style: 'currency', currency, minimumFractionDigits: 2, maximumFractionDigits: 2 })
    .formatToParts(BigInt(whole))
    .map((part) => part.type === 'fraction' ? fraction.padEnd(2, '0') : part.value)
    .join('')
}

function FinanceTable({ columns, children }: { columns: string[]; children: ReactNode }) {
  return <div className="api-table"><table>
    <thead><tr>{columns.map((label) => <th key={label} scope="col">{label}</th>)}</tr></thead>
    <tbody>{children}</tbody>
  </table></div>
}

function StatusFilter({ value, statuses, onChange }: {
  value: string; statuses: Record<string, string>; onChange: (value: string) => void
}) {
  return <label>Durum<select value={value} onChange={(event) => onChange(event.target.value)}>
    <option value="">Tümü</option>
    {Object.entries(statuses).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
  </select></label>
}

function VendorFilter({ token, value, onChange }: { token: string; value: string; onChange: (value: string) => void }) {
  const vendors = useAdminData<{ id: number; company_name: string }[]>('/api/vendors/admin', token)
  return <div>
    <label>Firma<select value={value} onChange={(event) => onChange(event.target.value)} disabled={!vendors.data}>
      <option value="">Tümü</option>
      {vendors.data?.map((vendor) => <option key={vendor.id} value={vendor.id}>{vendor.company_name}</option>)}
    </select></label>
    <LoadState loading={vendors.loading} error={vendors.error} retry={vendors.reload} />
  </div>
}

function FinanceHistory({ token, path, statuses }: { token: string; path: string; statuses: Record<string, string> }) {
  const [offset, setOffset] = useState(0)
  const history = useAdminData<Page<HistoryEntry>>(pagePath(path + '/history', offset), token)
  return <>
    <h4>Durum Geçmişi</h4>
    <LoadState loading={history.loading} error={history.error} retry={history.reload} />
    {history.data && <>
      {history.data.items.length === 0 ? <p>Durum geçmişi kaydı bulunamadı.</p> : <ul>
        {history.data.items.map((entry) => <li key={entry.id}>
          <time dateTime={entry.changed_at}>{dateTime(entry.changed_at)}</time>{' · '}
          {entry.old_status && (statuses[entry.old_status] ?? entry.old_status) + ' → '}
          {statuses[entry.new_status] ?? entry.new_status}
        </li>)}
      </ul>}
      <PageNav offset={offset} more={history.data.has_more} onChange={setOffset} />
    </>}
  </>
}

function RefundDetails({ token, path }: { token: string; path: string }) {
  const refund = useAdminData<RefundDetail>(path, token)
  return <>
    <LoadState loading={refund.loading} error={refund.error} retry={refund.reload} />
    {refund.data && <dl>
      <dt>İade gerekçesi</dt><dd>{refund.data.reason}</dd>
      <dt>Ödeme kaydı</dt><dd>#{refund.data.payment_id}</dd>
      <dt>Ödeme tutarı</dt><dd>{financeMoney(refund.data.payment_amount, refund.data.currency)}</dd>
      <dt>Sağlayıcı</dt><dd>{refund.data.provider}</dd>
    </dl>}
  </>
}

function PaymentTotals({ summary }: { summary: PaymentSummary }) {
  return <div className="stats-grid finance-summary" role="region" aria-label="Filtrelenen ödemelerin özeti">
    <div className="stat-card"><h3>Ödeme Denemesi</h3><p>{summary.attempt_count.toLocaleString('tr-TR')}</p></div>
    <div className="stat-card"><h3>Doğrulanan Ödeme</h3><p>{summary.verified_count.toLocaleString('tr-TR')}</p></div>
    <div className="stat-card"><h3>Brüt Tahsilat</h3><p>{financeMoney(summary.gross_collected, summary.currency)}</p></div>
  </div>
}

function Transactions({ token, kind }: { token: string; kind: TransactionKind }) {
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('')
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState<Payment | Refund | null>(null)
  const isPayment = kind === 'payments'
  const path = '/api/admin/' + kind
  const statuses: Record<string, string> = isPayment ? paymentLabels : refundLabels
  const records = useAdminData<FinancePage>(pagePath(path, offset, { q: query, status }), token)
  const changePage = (value: number) => { setOffset(value); setSelected(null) }

  return <>
    <form className="api-controls" onSubmit={(event) => { event.preventDefault(); setQuery(search.trim()); changePage(0) }}>
      <label>Sipariş, müşteri veya firma<input value={search} onChange={(event) => setSearch(event.target.value)} maxLength={100} /></label>
      <StatusFilter value={status} statuses={statuses} onChange={(value) => { setStatus(value); changePage(0) }} />
      <button type="submit">Ara</button>
      <button type="button" disabled={records.loading} onClick={() => { setSelected(null); records.reload() }}>Yenile</button>
    </form>
    <LoadState loading={records.loading} error={records.error} retry={records.reload} />
    {records.data && <>
      {records.data.summary && <PaymentTotals summary={records.data.summary} />}
      {records.data.items.length === 0 ? <p>{isPayment ? 'Ödeme bulunamadı.' : 'İade bulunamadı.'}</p> :
        <FinanceTable columns={['Kayıt', 'Sipariş', 'Müşteri', 'Firma', 'Tutar', 'Durum', 'Oluşturulma', isPayment ? 'Ödeme Tarihi' : 'İade Tarihi', 'Ayrıntı']}>
          {records.data.items.map((row) => <tr key={row.id}>
            <th scope="row">#{row.id}</th><td>{row.order_number}</td><td>{row.customer_name}</td><td>{row.vendor_name}</td>
            <td>{financeMoney(row.amount, row.currency)}</td><td>{statuses[row.status] ?? row.status}</td>
            <td>{dateTime(row.created_at)}</td><td>{dateOrDash('paid_at' in row ? row.paid_at : row.refunded_at)}</td>
            <td><button aria-label={(isPayment ? 'Ödeme' : 'İade') + ' #' + row.id + ' ayrıntısı'}
              aria-expanded={selected?.id === row.id} onClick={() => setSelected(selected?.id === row.id ? null : row)}>İncele</button></td>
          </tr>)}
        </FinanceTable>}
      <PageNav offset={offset} more={records.data.has_more} onChange={changePage} />
    </>}
    {selected && <section key={selected.id} className="api-detail" aria-label={isPayment ? 'Ödeme ayrıntısı' : 'İade ayrıntısı'}>
      <button onClick={() => setSelected(null)}>Ayrıntıyı Kapat</button>
      <h3>{isPayment ? 'Ödeme' : 'İade'} #{selected.id} · {selected.order_number}</h3>
      {'provider' in selected
        ? <p>{statuses[selected.status] ?? selected.status} · {selected.provider}</p>
        : <RefundDetails token={token} path={path + '/' + selected.id} />}
      <FinanceHistory token={token} path={path + '/' + selected.id} statuses={isPayment ? paymentHistoryLabels : refundLabels} />
    </section>}
  </>
}

const commissionPath = '/api/admin/finance/commissions'

function Commissions({ token }: { token: string }) {
  const [vendorId, setVendorId] = useState('')
  const [offset, setOffset] = useState(0)
  const records = useAdminData<Page<Commission>>(pagePath(commissionPath, offset, { vendor_id: vendorId }), token)

  return <>
    <div className="api-controls">
      <VendorFilter token={token} value={vendorId} onChange={(value) => { setVendorId(value); setOffset(0) }} />
      <button disabled={records.loading} onClick={records.reload}>Yenile</button>
    </div>
    <LoadState loading={records.loading} error={records.error} retry={records.reload} />
    {records.data && <>
      {records.data.items.length === 0 ? <p>Komisyon kaydı bulunamadı.</p> :
        <FinanceTable columns={['Ödeme Kaydı', 'Firma', 'Brüt Tutar', 'Komisyon Oranı', 'Komisyon', 'Firma Net Tutarı', 'Oluşturulma']}>
          {records.data.items.map((row) => <tr key={row.id}>
            <th scope="row">#{row.payment_id}</th><td>{row.vendor_name}</td><td>{financeMoney(row.gross_amount, row.currency)}</td>
            <td>%{Number(row.commission_rate).toLocaleString('tr-TR', { maximumFractionDigits: 2 })}</td>
            <td>{financeMoney(row.commission_amount, row.currency)}</td><td>{financeMoney(row.vendor_net_amount, row.currency)}</td>
            <td>{dateTime(row.created_at)}</td>
          </tr>)}
        </FinanceTable>}
      <PageNav offset={offset} more={records.data.has_more} onChange={setOffset} />
    </>}
  </>
}

function Payouts({ token }: { token: string }) {
  const [vendorId, setVendorId] = useState('')
  const [status, setStatus] = useState('')
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState<Payout | null>(null)
  const path = '/api/admin/finance/payouts'
  const records = useAdminData<Page<Payout>>(pagePath(path, offset, { vendor_id: vendorId, status }), token)
  const changePage = (value: number) => { setOffset(value); setSelected(null) }

  return <>
    <div className="api-controls">
      <VendorFilter token={token} value={vendorId} onChange={(value) => { setVendorId(value); changePage(0) }} />
      <StatusFilter value={status} statuses={payoutLabels} onChange={(value) => { setStatus(value); changePage(0) }} />
      <button disabled={records.loading} onClick={() => { setSelected(null); records.reload() }}>Yenile</button>
    </div>
    <LoadState loading={records.loading} error={records.error} retry={records.reload} />
    {records.data && <>
      {records.data.items.length === 0 ? <p>Hakediş kaydı bulunamadı.</p> :
        <FinanceTable columns={['Kayıt', 'Firma', 'Tutar', 'Durum', 'Talep Tarihi', 'Ödeme Tarihi', 'Ayrıntı']}>
          {records.data.items.map((row) => <tr key={row.id}>
            <th scope="row">#{row.id}</th><td>{row.vendor_name}</td><td>{financeMoney(row.amount, row.currency)}</td>
            <td>{payoutLabels[row.status] ?? row.status}</td><td>{dateTime(row.requested_at)}</td><td>{dateOrDash(row.paid_at)}</td>
            <td><button aria-label={'Hakediş #' + row.id + ' ayrıntısı'}
              aria-expanded={selected?.id === row.id} onClick={() => setSelected(selected?.id === row.id ? null : row)}>İncele</button></td>
          </tr>)}
        </FinanceTable>}
      <PageNav offset={offset} more={records.data.has_more} onChange={changePage} />
    </>}
    {selected && <section key={selected.id} className="api-detail" aria-label="Hakediş ayrıntısı">
      <button onClick={() => setSelected(null)}>Ayrıntıyı Kapat</button>
      <h3>Hakediş #{selected.id} · {selected.vendor_name}</h3>
      <p>Sağlayıcı · {selected.provider}</p>
      <FinanceHistory token={token} path={path + '/' + selected.id} statuses={payoutLabels} />
    </section>}
  </>
}

export default function OdemeYonetimi({ token }: { token: string }) {
  const [tab, setTab] = useState<Tab>('payments')
  return <section className="content-card">
    <h2>Ödemeler ve Komisyonlar</h2>
    <nav className="api-controls finance-tabs" aria-label="Finans kayıtları">
      {(Object.keys(labels) as Tab[]).map((key) => <button key={key} aria-pressed={tab === key}
        onClick={() => setTab(key)}>{labels[key]}</button>)}
    </nav>
    {tab === 'commissions' && <Commissions token={token} />}
    {tab === 'payouts' && <Payouts token={token} />}
    {(tab === 'payments' || tab === 'refunds') && <Transactions key={tab} token={token} kind={tab} />}
  </section>
}
