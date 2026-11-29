import { useState } from 'react'
import { LoadState } from './AdminListControls'
import { money, pagePath, useAdminData } from './adminData'

type Tab = 'Firma Parametreleri' | 'Rol ve Yetkiler' | 'Platform Ayarları'
type Vendor = { id: number; company_name: string; commission_rate: number | null; minimum_order_amount: number | null }
type Role = { code: string; name: string }

const tabs: Tab[] = ['Firma Parametreleri', 'Rol ve Yetkiler', 'Platform Ayarları']

export default function SistemAyarlari({ token }: { token: string }) {
  const [tab, setTab] = useState<Tab>('Firma Parametreleri')
  const vendors = useAdminData<Vendor[]>(tab === 'Firma Parametreleri' ? '/api/vendors/admin' : null, token)
  const roles = useAdminData<{ role_options: Role[] }>(tab === 'Rol ve Yetkiler' ? pagePath('/api/admin/users', 0) : null, token)
  return <section className="content-card">
    <h2>Sistem Ayarları ve Yetkilendirme</h2>
    <nav className="api-controls finance-tabs" aria-label="Ayar bölümleri">
      {tabs.map(item => <button key={item} aria-pressed={item === tab} onClick={() => setTab(item)}>{item}</button>)}
    </nav>

    {tab === 'Firma Parametreleri' && <>
      <p>Firmaların kayıtlı komisyon oranları ve minimum sipariş tutarları. Firma sahibi ve yöneticisi, kendi minimum tutarını Firma Paneli’nde düzenleyebilir.</p>
      <button disabled={vendors.loading} onClick={vendors.reload}>Değerleri Yenile</button>
      <LoadState {...vendors} retry={vendors.reload} />
      {vendors.data && (vendors.data.length ? <div className="api-table"><table>
        <thead><tr><th scope="col">Firma</th><th scope="col">Komisyon Oranı</th><th scope="col">Minimum Sipariş Tutarı</th></tr></thead>
        <tbody>{vendors.data.map(vendor => <tr key={vendor.id}>
          <th scope="row">{vendor.company_name}</th>
          <td>{typeof vendor.commission_rate === 'number'
            ? (vendor.commission_rate / 100).toLocaleString('tr-TR', { style: 'percent', maximumFractionDigits: 2 })
            : '—'}</td>
          <td>{typeof vendor.minimum_order_amount === 'number' ? money(vendor.minimum_order_amount) : '—'}</td>
        </tr>)}</tbody>
      </table></div> : <p>Firma bulunamadı.</p>)}
      <p>Komisyon oranını ve platform genelinde minimum tutarı değiştirmek için yönetim API’si gerekiyor.</p>
    </>}

    {tab === 'Rol ve Yetkiler' && <>
      <p>Kayıtlı roller kullanıcı yönetimi API’sinden alınır. Kullanıcının rollerini Kullanıcı Yönetimi’nde, firma üyeliği görevlerini Firma Paneli’ndeki Personel Yönetimi’nde inceleyebilirsiniz.</p>
      <LoadState {...roles} retry={roles.reload} />
      {roles.data && (roles.data.role_options.length ? <div className="api-table"><table>
        <thead><tr><th scope="col">Rol</th><th scope="col">Kod</th></tr></thead>
        <tbody>{roles.data.role_options.map(role => <tr key={role.code}><th scope="row">{role.name}</th><td>{role.code}</td></tr>)}</tbody>
      </table></div> : <p>Rol kaydı bulunamadı.</p>)}
      <p>Merkezi rol atama ve erişim kurallarını düzenleme için yönetim API’si gerekiyor.</p>
    </>}

    {tab === 'Platform Ayarları' && <dl>
      <dt>Bakım modu</dt><dd>Durum bilgisi ve açma/kapatma işlemi için yönetim API’si gerekiyor.</dd>
      <dt>Platform adı ve destek iletişim bilgileri</dt><dd>Kayıtlı platform bilgilerini okumak ve düzenlemek için yönetim API’si gerekiyor.</dd>
    </dl>}
  </section>
}
