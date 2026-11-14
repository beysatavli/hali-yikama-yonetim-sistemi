import { useState } from 'react'
import GirisEkrani from './GirisEkrani'
import type { GirisKullanicisi } from './GirisEkrani'
import './App.css'
import SiparisYonetimi from './SiparisYonetimi'
import RandevuYonetimi from './RandevuYonetimi'
import HaliFiyatYonetimi from './HaliFiyatYonetimi'
import YikamaOperasyonlari from './YikamaOperasyonlari'
import PersonelYonetimi from './PersonelYonetimi'
import AracTeslimatYonetimi from './AracTeslimatYonetimi'
import OdemeYonetimi from './OdemeYonetimi'
import Raporlar from './Raporlar'
import FirmaAyarlari from './FirmaAyarlari'



const menuItems = [
  'Genel Bakış',
  'Sipariş Yönetimi',
  'Randevular',
  'Halı ve Fiyat Yönetimi',
  'Yıkama Operasyonları',
  'Personel Yönetimi',
  'Araç ve Teslimatlar',
  'Ödemeler',
  'Raporlar',
  'Firma Ayarları',
]

function App() {
  const [aktifSayfa, setAktifSayfa] = useState('Genel Bakış')
  const [oturum, setOturum] = useState<{
    token: string
    kullanici: GirisKullanicisi
  } | null>(null)

  if (!oturum) {
    return (
      <GirisEkrani
        onGirisBasarili={(veri) => {
          setOturum({
            token: veri.access_token,
            kullanici: veri.user,
          })
        }}
      />
    )
  }

  return (
    <div className="firma-layout">
      <aside className="sidebar">
        <h2>Halı Yıkama</h2>
        <p>Firma Yönetim Paneli</p>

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
          <span>Firma Operasyon Yönetimi</span>
        </header>

        {aktifSayfa === 'Genel Bakış' ? (
          <>
            <div className="stats-grid">
              <div className="stat-card">
                <h3>Toplam Sipariş</h3>
                <p>—</p>
              </div>

              <div className="stat-card">
                <h3>Bekleyen Siparişler</h3>
                <p>—</p>
              </div>

              <div className="stat-card">
                <h3>Yıkamada Olanlar</h3>
                <p>—</p>
              </div>

              <div className="stat-card">
                <h3>Teslime Hazır</h3>
                <p>—</p>
              </div>
            </div>

            <section className="content-card">
              <h2>Firma Genel Durumu</h2>
              <p>
                Siparişleri, randevuları, yıkama süreçlerini
                ve teslimatları bu panelden takip edebilirsiniz.
              </p>
              <p>
                Veriler backend bağlantısından sonra gösterilecek.
              </p>
            </section>
          </>
       ) : aktifSayfa === 'Sipariş Yönetimi' ? (
  <SiparisYonetimi />
) : aktifSayfa === 'Randevular' ? (
  <RandevuYonetimi />
) : aktifSayfa === 'Halı ve Fiyat Yönetimi' ? (
  <HaliFiyatYonetimi />
) : aktifSayfa === 'Yıkama Operasyonları' ? (
  <YikamaOperasyonlari />
) : aktifSayfa === 'Personel Yönetimi' ? (
  <PersonelYonetimi />
) : aktifSayfa === 'Araç ve Teslimatlar' ? (
  <AracTeslimatYonetimi />
) : aktifSayfa === 'Ödemeler' ? (
  <OdemeYonetimi />
) : aktifSayfa === 'Raporlar' ? (
  <Raporlar />
) : aktifSayfa === 'Firma Ayarları' ? (
  <FirmaAyarlari />
) : (
  <section className="content-card">
    <h2>{aktifSayfa}</h2>
            <p>
              Bu bölümün özelliklerini sonraki adımlarda
              geliştireceğiz.
            </p>
          </section>
        )}
      </main>
    </div>
  )
}

export default App