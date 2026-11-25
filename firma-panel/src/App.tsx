import { useEffect, useState } from 'react'
import { api } from './pricingApi'
import type { Firma } from './pricingApi'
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
import FirmaProfilAyarlari from './FirmaProfilAyarlari'
import KuryeGorevleri from './KuryeGorevleri'

const companyRoles = ['vendor_owner', 'vendor_manager', 'operations_staff', 'quality_control']
const dispatchRoles = ['vendor_owner', 'vendor_manager', 'operations_staff']
const managementPages = ['Halı ve Fiyat Yönetimi', 'Personel Yönetimi', 'Ödemeler', 'Raporlar']
const dispatchPages = ['Randevular', 'Araç ve Teslimatlar']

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
  const [siparisIstatistikleri, setSiparisIstatistikleri] = useState({
  toplam: 0,
  bekleyen: 0,
  yikamada: 0,
  hazir: 0,
})
  const [oturum, setOturum] = useState<{
    token: string
    kullanici: GirisKullanicisi
  } | null>(null)
  const [firmalar, setFirmalar] = useState<(Firma & { owner_user_id: number })[]>([])
  const [vendorId, setVendorId] = useState<number | null>(null)
  const [firmaHatasi, setFirmaHatasi] = useState('')
  const [firmaYukleniyor, setFirmaYukleniyor] = useState(true)
  const [firmaYenile, setFirmaYenile] = useState(0)
  const [kuryeGorunumu, setKuryeGorunumu] = useState(false)
  const firmaToken = kuryeGorunumu ? undefined : oturum?.token
  useEffect(() => {
    if (!firmaToken) return
    let iptal = false
    api<(Firma & { owner_user_id: number })[]>('/api/vendors/accessible', firmaToken).then((veri) => {
      if (iptal) return
      setFirmalar(veri); setVendorId(veri.length === 1 ? veri[0].id : null)
      if (veri.length === 0) setFirmaHatasi('Bu hesap için onaylı ve aktif yetkili firma bulunamadı.')
    }).catch((error: unknown) => {
      if (!iptal) setFirmaHatasi(error instanceof Error ? error.message : 'Firma bilgisi alınamadı.')
    }).finally(() => { if (!iptal) setFirmaYukleniyor(false) })
    return () => { iptal = true }
  }, [firmaToken, firmaYenile])
useEffect(() => {
  if (!firmaToken || vendorId === null) return
  let iptal = false
  const token = firmaToken

  const istatistikleriGetir = async () => {
    try {
      const siparisler = await api<{ status: string }[]>(
        `/api/orders/vendor/${vendorId}`, token
      )

      if (iptal) return
      setSiparisIstatistikleri({
        toplam: siparisler.length,
        bekleyen: siparisler.filter(
          (s) => s.status === 'pending'
        ).length,
        yikamada: siparisler.filter(
          (s) => s.status === 'washing'
        ).length,
        hazir: siparisler.filter(
          (s) => s.status === 'ready_for_delivery'
        ).length,
      })
    } catch (error) {
      console.error('İstatistik hatası:', error)
    }
  }

  istatistikleriGetir()
  return () => { iptal = true }
}, [firmaToken, vendorId, aktifSayfa])
  if (!oturum) {
    return (
      <GirisEkrani
        onGirisBasarili={(veri) => {
          setFirmaYukleniyor(true); setFirmaHatasi('')
          setKuryeGorunumu(veri.user.roles.includes('courier') && !veri.user.roles.some((role) => companyRoles.includes(role)))
          setOturum({
            token: veri.access_token,
            kullanici: veri.user,
          })
        }}
      />
    )
  }

  const cikisYap = () => {
    setOturum(null); setFirmalar([]); setVendorId(null); setFirmaHatasi(''); setAktifSayfa('Genel Bakış')
    setKuryeGorunumu(false)
    setSiparisIstatistikleri({ toplam: 0, bekleyen: 0, yikamada: 0, hazir: 0 })
  }
  const canCourier = oturum.kullanici.roles.includes('courier')
  const canCompany = oturum.kullanici.roles.some((role) => companyRoles.includes(role))
  if (kuryeGorunumu && canCourier) {
    return <div className="firma-layout">
      <aside className="sidebar">
        <h2>Halı Yıkama</h2>
        <p>{oturum.kullanici.full_name}</p>
        {canCompany && <button onClick={() => {
          setFirmaHatasi(''); setFirmaYukleniyor(true); setKuryeGorunumu(false)
        }}>Firma Paneline Geç</button>}
        <button onClick={cikisYap}>Çıkış Yap</button>
      </aside>
      <main className="main-content"><KuryeGorevleri token={oturum.token} /></main>
    </div>
  }
  if (firmaYukleniyor || vendorId === null) {
    return <main style={{ padding: 32 }}>
      <h1>Firma Seçimi</h1>
      {firmaYukleniyor && <p role="status">Yetkili firmalar yükleniyor...</p>}
      {firmaHatasi && <p role="alert">{firmaHatasi}</p>}
      {firmalar.length > 1 && <label>Firma
        <select aria-label="Firma seçimi" value="" onChange={(e) => setVendorId(e.target.value ? Number(e.target.value) : null)}>
          <option value="">Firma seçin...</option>
          {firmalar.map((firma) => <option key={firma.id} value={firma.id}>{firma.company_name}</option>)}
        </select>
      </label>}
      <button disabled={firmaYukleniyor} onClick={() => {
        setFirmaYukleniyor(true); setFirmaHatasi(''); setFirmalar([]); setVendorId(null)
        setFirmaYenile((v) => v + 1)
      }}>Tekrar Dene</button>
      {canCourier && <button onClick={() => setKuryeGorunumu(true)}>Görevlerim</button>}
      <button onClick={cikisYap}>Çıkış Yap</button>
    </main>
  }
  const firmaYonetimYetkisi = oturum.kullanici.roles.some((rol) => ['vendor_owner', 'vendor_manager'].includes(rol))
  const tasimaYetkisi = oturum.kullanici.roles.some((role) => dispatchRoles.includes(role))

  return (
    <div className="firma-layout">
      <aside className="sidebar">
        <h2>Halı Yıkama</h2>
        <p>{firmalar.find((f) => f.id === vendorId)?.company_name}</p>
        {firmalar.length > 1 && <select aria-label="Firma seçimi" value={vendorId} onChange={(e) => {
          setVendorId(Number(e.target.value)); setAktifSayfa('Genel Bakış')
          setSiparisIstatistikleri({ toplam: 0, bekleyen: 0, yikamada: 0, hazir: 0 })
        }}>{firmalar.map((firma) => <option key={firma.id} value={firma.id}>{firma.company_name}</option>)}</select>}
        <button onClick={cikisYap}>Çıkış Yap</button>
        {canCourier && <button onClick={() => setKuryeGorunumu(true)}>Görevlerim</button>}

        <nav>
          {menuItems.filter((item) =>
            (!managementPages.includes(item) || firmaYonetimYetkisi) && (!dispatchPages.includes(item) || tasimaYetkisi)
          ).map((item) => (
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
                <p>{siparisIstatistikleri.toplam}</p>
              </div>

              <div className="stat-card">
                <h3>Bekleyen Siparişler</h3>
                <p>{siparisIstatistikleri.bekleyen}</p>
              </div>

              <div className="stat-card">
                <h3>Yıkamada Olanlar</h3>
                <p>{siparisIstatistikleri.yikamada}</p>
              </div>

              <div className="stat-card">
                <h3>Teslime Hazır</h3>
                <p>{siparisIstatistikleri.hazir}</p>
              </div>
            </div>

            <section className="content-card">
              <h2>Firma Genel Durumu</h2>
              <p>
                Siparişleri, randevuları, yıkama süreçlerini
                ve teslimatları bu panelden takip edebilirsiniz.
              </p>
              <p>
                Sipariş sayıları seçili firmanın backend kayıtlarından alınır.
              </p>
            </section>
          </>
       ) : aktifSayfa === 'Sipariş Yönetimi' ? (
  <SiparisYonetimi key={vendorId} token={oturum.token} vendorId={vendorId} roles={oturum.kullanici.roles} />
) : aktifSayfa === 'Randevular' ? (
  <RandevuYonetimi key={vendorId} token={oturum.token} vendorId={vendorId} canPlanPickup={firmaYonetimYetkisi} />
) : aktifSayfa === 'Halı ve Fiyat Yönetimi' ? (
  <HaliFiyatYonetimi key={vendorId} token={oturum.token} vendorId={vendorId} />
) : aktifSayfa === 'Yıkama Operasyonları' ? (
  <YikamaOperasyonlari key={vendorId} token={oturum.token} vendorId={vendorId} roles={oturum.kullanici.roles} />
) : aktifSayfa === 'Personel Yönetimi' && firmaYonetimYetkisi ? (
  <PersonelYonetimi key={vendorId} vendorId={vendorId} token={oturum.token} actorId={oturum.kullanici.id}
    ownerUserId={firmalar.find((firma) => firma.id === vendorId)?.owner_user_id} />
) : aktifSayfa === 'Araç ve Teslimatlar' ? (
  <AracTeslimatYonetimi key={vendorId} token={oturum.token} vendorId={vendorId} />
) : aktifSayfa === 'Ödemeler' && firmaYonetimYetkisi ? (
  <OdemeYonetimi key={vendorId} vendorId={vendorId} token={oturum.token} />
) : aktifSayfa === 'Raporlar' && firmaYonetimYetkisi ? (
  <Raporlar key={vendorId} vendorId={vendorId} token={oturum.token} />
) : aktifSayfa === 'Firma Ayarları' ? (
  <>
    {firmaYonetimYetkisi && <FirmaProfilAyarlari key={vendorId} token={oturum.token} vendorId={vendorId}
      onSaved={(name) => setFirmalar((onceki) => onceki.map((firma) => firma.id === vendorId ? { ...firma, company_name: name } : firma))} />}
    <details><summary>Çalışma saatleri ve kapasite taslağı (kaydedilmez)</summary><FirmaAyarlari /></details>
  </>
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
