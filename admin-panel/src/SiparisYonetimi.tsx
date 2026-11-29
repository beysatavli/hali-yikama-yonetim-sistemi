import OrderHistory from './OrderHistory'
import { useState } from 'react'
import { LoadState, PageNav } from './AdminListControls'
import { dateTime, money, orderLabels, pagePath, useAdminData, type Page } from './adminData'

type Order = {
  id: number; order_number: string; customer_name: string; vendor_name: string; status: string
  carpet_count: number; amount: string | null; currency: string | null; created_at: string
  payment_status: string | null; payment_verified: boolean
}
type OrderDetail = Order & { carpets: { id: number; declared_name: string; declared_sqm: string | null }[] }
const paymentLabels: Record<string, string> = {
  pending: 'Bekliyor', processing: 'İşleniyor', failed: 'Başarısız', cancelled: 'İptal edildi',
}
function OrderDetails({ token, id, close }: { token: string; id: number; close: () => void }) {
  const detail = useAdminData<OrderDetail>('/api/admin/orders/' + id, token)
  return <section className="api-detail" aria-label="Sipariş ayrıntısı">
    <button onClick={close}>Ayrıntıyı Kapat</button>
    <LoadState {...detail} retry={detail.reload} />
    {detail.data && <>
      <h3>{detail.data.order_number}</h3>
      {detail.data.carpets.length > 0 && <ul>{detail.data.carpets.map((carpet) => <li key={carpet.id}>
        {carpet.declared_name}{carpet.declared_sqm === null ? '' : ' · ' + carpet.declared_sqm + ' m²'}
      </li>)}</ul>}
      <OrderHistory token={token} id={id} />
    </>}
  </section>
}

export default function SiparisYonetimi({ token }: { token: string }) {
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('')
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState<number | null>(null)
  const orders = useAdminData<Page<Order>>(pagePath('/api/admin/orders', offset, { q: query, status }), token)
  const reset = () => { setOffset(0); setSelected(null) }

  return <section className="content-card">
    <h2>Tüm Siparişler</h2>
    <form className="api-controls" onSubmit={(event) => { event.preventDefault(); setQuery(search.trim()); reset() }}>
      <label>Sipariş, müşteri veya firma<input value={search} onChange={(event) => setSearch(event.target.value)} maxLength={100} /></label>
      <label>Durum<select value={status} onChange={(event) => { setStatus(event.target.value); reset() }}>
        <option value="">Tümü</option>
        {Object.entries(orderLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </select></label>
      <button type="submit">Ara</button>
    </form>
    <LoadState {...orders} retry={orders.reload} />
    {orders.data && <>
      {orders.data.items.length === 0 ? <p>Sipariş bulunamadı.</p> : <div className="api-table"><table>
        <thead><tr>{['Sipariş', 'Müşteri', 'Firma', 'Halı', 'Tutar', 'Durum', 'Ödeme', 'Tarih', 'Ayrıntı']
          .map((label) => <th key={label} scope="col">{label}</th>)}</tr></thead>
        <tbody>{orders.data.items.map((order) => <tr key={order.id}>
          <th scope="row">{order.order_number}</th><td>{order.customer_name}</td><td>{order.vendor_name}</td>
          <td>{order.carpet_count}</td><td>{money(order.amount, order.currency ?? 'TRY')}</td>
          <td>{orderLabels[order.status] ?? order.status}</td>
          <td>{order.payment_verified ? 'Doğrulandı' : order.payment_status === 'succeeded' ? 'Doğrulama bekliyor' :
            paymentLabels[order.payment_status ?? ''] ?? '—'}</td>
          <td>{dateTime(order.created_at)}</td>
          <td><button aria-label={order.order_number + ' ayrıntısı'} onClick={() => setSelected(order.id)}>İncele</button></td>
        </tr>)}</tbody>
      </table></div>}
      <PageNav offset={offset} more={orders.data.has_more} onChange={(value) => { setOffset(value); setSelected(null) }} />
    </>}
    {selected !== null && <OrderDetails key={selected} id={selected} token={token} close={() => setSelected(null)} />}
  </section>
}
