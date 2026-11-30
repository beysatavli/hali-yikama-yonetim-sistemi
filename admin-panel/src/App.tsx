import { useState } from 'react'
import './App.css'
import GirisEkrani from './GirisEkrani'
import { LoadState } from './AdminListControls'
import { useAdminData } from './adminData'
import FirmaYonetimi from './FirmaYonetimi'
import KullaniciYonetimi from './KullaniciYonetimi'
import SiparisYonetimi from './SiparisYonetimi'
import OdemeYonetimi from './OdemeYonetimi'
import SikayetYonetimi from './SikayetYonetimi'
import IcerikYonetimi from './IcerikYonetimi'
import Raporlar from './Raporlar'
import KampanyaBildirimYonetimi from './KampanyaBildirimYonetimi'
import SistemAyarlari from './SistemAyarlari'
import AbonelikYonetimi from './AbonelikYonetimi'

const overviewLabels = {
  total_vendors: 'Toplam Firma', total_users: 'Toplam Kullanıcı',
  total_orders: 'Toplam Sipariş', pending_vendor_applications: 'Bekleyen Firma Başvuruları',
}
type Metric = keyof typeof overviewLabels

function Overview({ token }: { token: string }) {
  const result = useAdminData<Record<Metric, number>>('/api/admin/overview', token)
  const counts = result.data
  return <>
    <LoadState {...result} retry={result.reload} />
    {counts && <div className="stats-grid">
      {(Object.keys(overviewLabels) as Metric[]).map((key) => <div className="stat-card" key={key}>
        <h3>{overviewLabels[key]}</h3><p>{counts[key]}</p>
      </div>)}
    </div>}
  </>
}

const pages = {
  'Genel Bakış': Overview,
  'Firma Yönetimi': FirmaYonetimi,
  'Kullanıcı Yönetimi': KullaniciYonetimi,
  'Siparişler': SiparisYonetimi,
  'Ödemeler ve Komisyonlar': OdemeYonetimi,
  'Şikâyetler ve Yorumlar': SikayetYonetimi,
  'İçerik Yönetimi': IcerikYonetimi,
  'Raporlar': Raporlar,
  'Kampanyalar ve Bildirimler': KampanyaBildirimYonetimi,
  'Sistem Ayarları': SistemAyarlari,
  'Abonelikler': AbonelikYonetimi,
}

export default function App() {
  const [token, setToken] = useState<string | null>(null)
  const [active, setActive] = useState<keyof typeof pages>('Genel Bakış')
  if (!token) return <GirisEkrani onLogin={setToken} />
  const Page = pages[active]

  return <div className="admin-layout">
    <aside className="sidebar">
      <h2>Halı Yıkama</h2>
      <p>Merkezi Admin Paneli</p>
      <button onClick={() => { setToken(null); setActive('Genel Bakış') }}>Çıkış Yap</button>
      <nav>{(Object.keys(pages) as (keyof typeof pages)[]).map((item) =>
        <button key={item} className={active === item ? 'active' : ''} onClick={() => setActive(item)}>{item}</button>
      )}</nav>
    </aside>
    <main className="main-content">
      <header><h1>{active}</h1><span>Platform Yönetimi</span></header>
      <Page token={token} />
    </main>
  </div>
}
