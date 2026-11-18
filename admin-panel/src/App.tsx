import { useEffect, useState } from 'react'
import './App.css'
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
  const [toplamFirma, setToplamFirma] = useState<number | null>(null)

useEffect(() => {
  fetch('http://127.0.0.1:8000/api/vendors/')
    .then((response) => {
      if (!response.ok) {
        throw new Error('Firma verileri alınamadı')
      }
      return response.json()
    })
    .then((data) => {
      setToplamFirma(data.length)
    })
    .catch((error) => {
      console.error('API hatası:', error)
    })
}, [])
  const [aktifSayfa, setAktifSayfa] = useState('Genel Bakış')

  return (
    <div className="admin-layout">
      <aside className="sidebar">
        <h2>Halı Yıkama</h2>
        <p>Merkezi Admin Paneli</p>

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

        {aktifSayfa === 'Genel Bakış' ? (
          <>
            <div className="stats-grid">
              <div className="stat-card">
                <h3>Toplam Firma</h3>
<p>{toplamFirma === null ? '—' : toplamFirma}</p>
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
                <p>—</p>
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
  <FirmaYonetimi />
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
