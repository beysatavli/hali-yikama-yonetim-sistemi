import { useState } from 'react'
import { LoadState } from './AdminListControls'
import PlatformAyarlari from './PlatformAyarlari'
import { request } from './api'
import { money, pagePath, useAdminAction, useAdminData } from './adminData'

type Tab = 'Firma Parametreleri' | 'Rol ve Yetkiler' | 'Platform Ayarları'
type Vendor = { id: number; company_name: string; commission_rate: number | null; minimum_order_amount: number | null }
type Role = { code: string; name: string }

const tabs: Tab[] = ['Firma Parametreleri', 'Rol ve Yetkiler', 'Platform Ayarları']

function CommissionForm({ vendor, token, save }: { vendor: Vendor; token: string; save: (rate: number) => void }) {
  const [rate, setRate] = useState(String(vendor.commission_rate ?? ''))
  const action = useAdminAction()
  return <form className="api-controls" onSubmit={event => {
    event.preventDefault()
    if (!rate || !Number.isFinite(Number(rate)) || Number(rate) < 0 || Number(rate) > 100) return
    void action.run(async () => {
      const result = await request<{ commission_rate: string | number }>(
        `/api/admin/finance/vendors/${vendor.id}/commission-rate`, token, 'PATCH', { commission_rate: rate })
      save(Number(result.commission_rate))
    })
  }}>
    <label>Komisyon oranı (%) <input required type="number" min={0} max={100} step="0.01" value={rate}
      disabled={action.busy} onChange={event => setRate(event.target.value)} /></label>
    <button disabled={action.busy || rate === '' || Number(rate) === vendor.commission_rate}>Oranı Kaydet</button>
    {action.error && <p role="alert">{action.error}</p>}
  </form>
}

export default function SistemAyarlari({ token }: { token: string }) {
  const [tab, setTab] = useState<Tab>('Firma Parametreleri')
  const [editing, setEditing] = useState<number | null>(null)
  const [rates, setRates] = useState<Record<number, number>>({})
  const [notice, setNotice] = useState('')
  const vendors = useAdminData<Vendor[]>(tab === 'Firma Parametreleri' ? '/api/vendors/admin' : null, token)
  const roles = useAdminData<{ role_options: Role[] }>(tab === 'Rol ve Yetkiler' ? pagePath('/api/admin/users', 0) : null, token)
  return <section className="content-card">
    <h2>Sistem Ayarları ve Yetkilendirme</h2>
    <nav className="api-controls finance-tabs" aria-label="Ayar bölümleri">
      {tabs.map(item => <button key={item} aria-pressed={item === tab} onClick={() => setTab(item)}>{item}</button>)}
    </nav>

    {tab === 'Firma Parametreleri' && <>
      <p>Firmaların kayıtlı komisyon oranları ve minimum sipariş tutarları. Firma sahibi ve yöneticisi, kendi minimum tutarını Firma Paneli’nde düzenleyebilir.</p>
      <button disabled={vendors.loading} onClick={() => { setRates({}); setEditing(null); setNotice(''); vendors.reload() }}>Değerleri Yenile</button>
      <LoadState {...vendors} retry={vendors.reload} />
      {notice && <p role="status">{notice}</p>}
      {vendors.data && (vendors.data.length ? <div className="api-table"><table>
        <thead><tr><th scope="col">Firma</th><th scope="col">Komisyon Oranı</th><th scope="col">Minimum Sipariş Tutarı</th><th scope="col">İşlem</th></tr></thead>
        <tbody>{vendors.data.map(item => {
          const vendor = { ...item, commission_rate: rates[item.id] ?? item.commission_rate }
          return <tr key={vendor.id}>
          <th scope="row">{vendor.company_name}</th>
          <td>{typeof vendor.commission_rate === 'number'
            ? (vendor.commission_rate / 100).toLocaleString('tr-TR', { style: 'percent', maximumFractionDigits: 2 })
            : '—'}</td>
          <td>{typeof vendor.minimum_order_amount === 'number' ? money(vendor.minimum_order_amount) : '—'}</td>
          <td>{editing === vendor.id ? <CommissionForm vendor={vendor} token={token} save={rate => {
            setRates(previous => ({ ...previous, [vendor.id]: rate }))
            setEditing(null); setNotice('Komisyon oranı kaydedildi.')
          }} /> : <button onClick={() => { setEditing(vendor.id); setNotice('') }}>Komisyonu Düzenle</button>}</td>
        </tr>})}</tbody>
      </table></div> : <p>Firma bulunamadı.</p>)}
      <p>Yeni oran, sonradan doğrulanan ödemelere uygulanır. Platform minimumu Platform Ayarları sekmesinden düzenlenir.</p>
    </>}

    {tab === 'Rol ve Yetkiler' && <>
      <p>Kayıtlı roller kullanıcı yönetimi API’sinden alınır. Kullanıcının rollerini Kullanıcı Yönetimi’nde, firma üyeliği görevlerini Firma Paneli’ndeki Personel Yönetimi’nde inceleyebilirsiniz.</p>
      <LoadState {...roles} retry={roles.reload} />
      {roles.data && (roles.data.role_options.length ? <div className="api-table"><table>
        <thead><tr><th scope="col">Rol</th><th scope="col">Kod</th></tr></thead>
        <tbody>{roles.data.role_options.map(role => <tr key={role.code}><th scope="row">{role.name}</th><td>{role.code}</td></tr>)}</tbody>
      </table></div> : <p>Rol kaydı bulunamadı.</p>)}
      <p>Üst yöneticiler Kullanıcı Yönetimi’nde müşteri ve yönetici rollerini atayabilir veya geri alabilir.</p>
    </>}

    {tab === 'Platform Ayarları' && <PlatformAyarlari token={token} />}
  </section>
}
