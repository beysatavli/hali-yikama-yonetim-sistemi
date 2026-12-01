import { useCallback, useEffect, useState } from 'react'
import { api } from './pricingApi'
import { LoadFeedback } from './OperationsFeedback'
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
import FirmaSaatAraliklari from './FirmaSaatAraliklari'
import FirmaProfilAyarlari from './FirmaProfilAyarlari'
import FirmaAbonelikleri from './FirmaAbonelikleri'
import KuryeGorevleri from './KuryeGorevleri'
import { readPages, useOperationsData } from './operationsApi'

const companyRoles = ['vendor_owner', 'vendor_manager', 'operations_staff', 'quality_control']
const dispatchRoles = ['vendor_owner', 'vendor_manager', 'operations_staff']
type FirmaKapsami = Firma & { owner_user_id: number; roles: string[] }
type Uyelik = { vendor_id: number; is_active: boolean; joined_at: string; left_at: string | null; roles: { role_code: string; revoked_at: string | null }[] }
const managementPages = ['Halı ve Fiyat Yönetimi', 'Personel Yönetimi', 'Ödemeler', 'Raporlar', 'Abonelikler']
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
  'Abonelikler',
  'Raporlar',
  'Firma Ayarları',
]

function App() {
  const [aktifSayfa, setAktifSayfa] = useState('Genel Bakış')
  const [oturum, setOturum] = useState<{
    token: string
    kullanici: GirisKullanicisi
  } | null>(null)
  const [firmalar, setFirmalar] = useState<FirmaKapsami[]>([])
  const [vendorId, setVendorId] = useState<number | null>(null)
  const [firmaHatasi, setFirmaHatasi] = useState('')
  const [firmaYukleniyor, setFirmaYukleniyor] = useState(true)
  const [firmaYenile, setFirmaYenile] = useState(0)
  const [kuryeGorunumu, setKuryeGorunumu] = useState(false)
  const firmaToken = kuryeGorunumu ? undefined : oturum?.token
  const actorId = oturum?.kullanici.id
  useEffect(() => {
    if (!firmaToken || actorId === undefined) return
    let iptal = false
    Promise.all([
      api<Omit<FirmaKapsami, 'roles'>[]>('/api/vendors/accessible', firmaToken),
      readPages<Uyelik>('/api/vendor-staff/me', firmaToken),
    ]).then(([vendors, memberships]) => {
      const veri = vendors.map(vendor => {
        const roles = memberships.filter(item => item.vendor_id === vendor.id && item.is_active && !item.left_at &&
          Date.parse(item.joined_at) <= Date.now())
          .flatMap(item => item.roles.filter(role => !role.revoked_at).map(role => role.role_code))
        if (vendor.owner_user_id === actorId) roles.push('vendor_owner')
        return { ...vendor, roles: [...new Set(roles)] }
      }).filter(vendor => vendor.roles.some(role => companyRoles.includes(role)))
      if (iptal) return
      setFirmalar(veri); setVendorId(veri.length === 1 ? veri[0].id : null)
      if (veri.length === 0) setFirmaHatasi('Bu hesap için onaylı ve aktif yetkili firma bulunamadı.')
    }).catch((error: unknown) => {
      if (!iptal) setFirmaHatasi(error instanceof Error ? error.message : 'Firma bilgisi alınamadı.')
    }).finally(() => { if (!iptal) setFirmaYukleniyor(false) })
    return () => { iptal = true }
  }, [firmaToken, firmaYenile, actorId])
  const loadStatistics = useCallback(async () => {
    if (!firmaToken || vendorId === null || aktifSayfa !== 'Genel Bakış') return null
    const orders = await api<{ status: string }[]>(`/api/orders/vendor/${vendorId}`, firmaToken)
    return {
      toplam: orders.length,
      bekleyen: orders.filter(order => order.status === 'pending').length,
      yikamada: orders.filter(order => order.status === 'washing').length,
      hazir: orders.filter(order => order.status === 'ready_for_delivery').length,
    }
  }, [firmaToken, vendorId, aktifSayfa])
  const statistics = useOperationsData(loadStatistics)
  const signedIn = Boolean(oturum)
  const platform = useOperationsData(useCallback(() => signedIn
    ? api<{ maintenance_mode: boolean; minimum_order_amount: string | number }>('/api/platform/settings', '')
    : Promise.resolve(null), [signedIn]))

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
  const firmaRolleri = firmalar.find(firma => firma.id === vendorId)?.roles ?? []
  const firmaYonetimYetkisi = firmaRolleri.some((rol) => ['vendor_owner', 'vendor_manager'].includes(rol))
  const tasimaYetkisi = firmaRolleri.some((role) => dispatchRoles.includes(role))

  return (
    <div className="firma-layout">
      <aside className="sidebar">
        <h2>Halı Yıkama</h2>
        <p>{firmalar.find((f) => f.id === vendorId)?.company_name}</p>
        {firmalar.length > 1 && <select aria-label="Firma seçimi" value={vendorId} onChange={(e) => {
          setVendorId(Number(e.target.value)); setAktifSayfa('Genel Bakış')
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

        {platform.data?.maintenance_mode && <p className="content-card" role="status">
          Platform bakım modunda. Yeni sipariş alımı durduruldu. Mevcut sipariş ve ödeme işlemlerini sürdürebilirsiniz.
        </p>}
        {['Firma Ayarları', 'Halı ve Fiyat Yönetimi'].includes(aktifSayfa) && <section className="content-card" aria-label="Platform sipariş ayarları">
          <h2>Platform Sipariş Ayarları</h2>
          <LoadFeedback {...platform} />
          <button disabled={platform.loading} onClick={platform.reload}>Platform Ayarlarını Yenile</button>
          {platform.data && <p>Platform minimum sipariş tutarı {Number(platform.data.minimum_order_amount).toLocaleString('tr-TR', {
            style: 'currency', currency: 'TRY',
          })}. Firmanızın minimum tutarı ayrı uygulanır.</p>}
        </section>}
        {aktifSayfa === 'Genel Bakış' ? (
          <>
            {statistics.loading && <p role="status">Sipariş sayıları yükleniyor...</p>}
            {statistics.error && <p role="alert">{statistics.error}</p>}
            <button disabled={statistics.loading} onClick={statistics.reload}>Verileri Yenile</button>
            <div className="stats-grid">
              <div className="stat-card">
                <h3>Toplam Sipariş</h3>
                <p>{statistics.data?.toplam ?? '—'}</p>
              </div>

              <div className="stat-card">
                <h3>Bekleyen Siparişler</h3>
                <p>{statistics.data?.bekleyen ?? '—'}</p>
              </div>

              <div className="stat-card">
                <h3>Yıkamada Olanlar</h3>
                <p>{statistics.data?.yikamada ?? '—'}</p>
              </div>

              <div className="stat-card">
                <h3>Teslime Hazır</h3>
                <p>{statistics.data?.hazir ?? '—'}</p>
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
  <SiparisYonetimi key={vendorId} token={oturum.token} vendorId={vendorId} roles={firmaRolleri} />
) : aktifSayfa === 'Randevular' && tasimaYetkisi ? (
  <RandevuYonetimi key={vendorId} token={oturum.token} vendorId={vendorId} canPlanPickup={firmaYonetimYetkisi} />
) : aktifSayfa === 'Halı ve Fiyat Yönetimi' && firmaYonetimYetkisi ? (
  <HaliFiyatYonetimi key={vendorId} token={oturum.token} vendorId={vendorId} />
) : aktifSayfa === 'Yıkama Operasyonları' ? (
  <YikamaOperasyonlari key={vendorId} token={oturum.token} vendorId={vendorId} roles={firmaRolleri} />
) : aktifSayfa === 'Personel Yönetimi' && firmaYonetimYetkisi ? (
  <PersonelYonetimi key={vendorId} vendorId={vendorId} token={oturum.token} actorId={oturum.kullanici.id}
    ownerUserId={firmalar.find((firma) => firma.id === vendorId)?.owner_user_id} />
) : aktifSayfa === 'Araç ve Teslimatlar' && tasimaYetkisi ? (
  <AracTeslimatYonetimi key={vendorId} token={oturum.token} vendorId={vendorId} />
) : aktifSayfa === 'Ödemeler' && firmaYonetimYetkisi ? (
  <OdemeYonetimi key={vendorId} vendorId={vendorId} token={oturum.token} />
) : aktifSayfa === 'Abonelikler' && firmaYonetimYetkisi ? (
  <FirmaAbonelikleri key={vendorId} vendorId={vendorId} token={oturum.token} canManage={firmaRolleri.includes('vendor_owner')} />
) : aktifSayfa === 'Raporlar' && firmaYonetimYetkisi ? (
  <Raporlar key={vendorId} vendorId={vendorId} token={oturum.token} />
) : aktifSayfa === 'Firma Ayarları' ? (
  <>
    {firmaYonetimYetkisi && <FirmaProfilAyarlari key={vendorId} token={oturum.token} vendorId={vendorId}
      onSaved={(name) => setFirmalar((onceki) => onceki.map((firma) => firma.id === vendorId ? { ...firma, company_name: name } : firma))} />}
    {tasimaYetkisi && <section className="content-card">
      <h2>Saat Aralıkları ve Kapasite</h2>
      <FirmaSaatAraliklari key={vendorId} token={oturum.token} vendorId={vendorId} />
    </section>}
    <section className="content-card">
      {firmaYonetimYetkisi && <button onClick={() => setAktifSayfa('Halı ve Fiyat Yönetimi')}>Minimum Sipariş Tutarını Düzenle</button>}
      <p>Firmayı askıya alma ve yeniden etkinleştirme işlemlerini platform yöneticisi yürütür.</p>
    </section>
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
