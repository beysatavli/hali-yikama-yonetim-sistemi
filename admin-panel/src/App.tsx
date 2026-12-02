import { useEffect, useState } from 'react'
import './App.css'
import GirisEkrani from './GirisEkrani'
import { request } from './api'
import FirmaYonetimi from './FirmaYonetimi'
import KullaniciYonetimi from './KullaniciYonetimi'
import SiparisYonetimi from './SiparisYonetimi'
import OdemeYonetimi from './OdemeYonetimi'
import SikayetYonetimi from './SikayetYonetimi'
import IcerikYonetimi from './IcerikYonetimi'
import Raporlar from './Raporlar'
import KampanyaBildirimYonetimi from './KampanyaBildirimYonetimi'
import SistemAyarlari from './SistemAyarlari'

const menuItems = [
  'Genel Bakış',
  'Firma Yönetimi',
  'Kullanıcı Yönetimi',
  'Siparişler',
  'Ödemeler ve Komisyonlar',
  'Şikâyetler ve Yorumlar',
  'İçerik Yönetimi',
  'Raporlar',
  'Kampanyalar ve Bildirimler',
  'Sistem Ayarları',
]

function App() {
  const [token, setToken] = useState<string | null>(null)
  const [firmalar, setFirmalar] = useState<{ status: string }[] | null>(null)
  const [hata, setHata] = useState('')
  const [aktifSayfa, setAktifSayfa] = useState('Genel Bakış')
  useEffect(() => {
    if (!token) return
    let iptal = false
    request<{ status: string }[]>('/api/vendors/admin', token)
      .then((veri) => { if (!iptal) setFirmalar(veri) })
      .catch((error: unknown) => { if (!iptal) setHata(error instanceof Error ? error.message : 'Firma verileri alınamadı.') })
    return () => { iptal = true }
  }, [token, aktifSayfa])
  if (!token) return <GirisEkrani onLogin={(value) => { setToken(value); setHata('') }} />

  return (
    <div className="admin-layout">
      <aside className="sidebar">
        <h2>Halı Yıkama</h2>
        <p>Merkezi Admin Paneli</p>
        <button onClick={() => { setToken(null); setFirmalar(null); setHata(''); setAktifSayfa('Genel Bakış') }}>Çıkış Yap</button>

        <nav>
          {menuItems.map((item) => (
            <button
              key={item}
              className={aktifSayfa === item ? 'active' : ''}
              onClick={() => setAktifSayfa(item)}
            >
              {item}
            </button>
          ))}
        </nav>
      </aside>

      <main className="main-content">
        <header>
          <h1>{aktifSayfa}</h1>
          <span>Platform Yönetimi</span>
        </header>

        {hata && <p role="alert">{hata}</p>}
        {aktifSayfa === 'Genel Bakış' ? (
          <>
            <div className="stats-grid">
              <div className="stat-card">
                <h3>Toplam Firma</h3>
<p>{firmalar === null ? '—' : firmalar.length}</p>
              </div>

              <div className="stat-card">
                <h3>Toplam Kullanıcı</h3>
                <p>—</p>
              </div>

              <div className="stat-card">
                <h3>Toplam Sipariş</h3>
                <p>—</p>
              </div>

              <div className="stat-card">
                <h3>Bekleyen Firma Başvuruları</h3>
                <p>{firmalar === null ? '—' : firmalar.filter((firma) => firma.status === 'pending').length}</p>
              </div>
            </div>

            <section className="content-card">
              <h2>Platform Genel Durumu</h2>
              <p>
                Firma başvuruları, siparişler, ödemeler ve kullanıcı
                işlemleri bu panel üzerinden takip edilecek.
              </p>
              <p>Veriler backend bağlantısı tamamlandığında gösterilecek.</p>
            </section>
         </>
      ) : aktifSayfa === 'Firma Yönetimi' ? (
  <FirmaYonetimi token={token} />
) : aktifSayfa === 'Kullanıcı Yönetimi' ? (
  <KullaniciYonetimi />
) : aktifSayfa === 'Siparişler' ? (
  <SiparisYonetimi />
) : aktifSayfa === 'Ödemeler ve Komisyonlar' ? (
  <OdemeYonetimi />
) : aktifSayfa === 'Şikâyetler ve Yorumlar' ? (
  <SikayetYonetimi />
) : aktifSayfa === 'İçerik Yönetimi' ? (
  <IcerikYonetimi />
) : aktifSayfa === 'Raporlar' ? (
  <Raporlar />
) : aktifSayfa === 'Kampanyalar ve Bildirimler' ? (
  <KampanyaBildirimYonetimi />
) : aktifSayfa === 'Sistem Ayarları' ? (
  <SistemAyarlari />
) : (
        <section className="content-card">
          <h2>{aktifSayfa}</h2>
          <p>Bu bölümün özelliklerini sonraki adımlarda geliştireceğiz.</p>
        </section>
      )}
      </main>
    </div>
  )
}

export default App
