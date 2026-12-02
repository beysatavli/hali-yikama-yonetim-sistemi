import { useEffect, useState } from 'react'
import { api, kategoriler, loadCategory, savePrice, setPriceStatus, deletePrice, saveMinimum } from './pricingApi'
import type { Firma, Kategori, Katalog, Hizmet, FiyatBirimi } from './pricingApi'

const bosVeriler = (): Record<Kategori, Hizmet[]> => ({ 'Halı Türleri': [], 'Leke Çıkarma': [], 'Ek Hizmetler': [], 'Servis Ücretleri': [] })
const bosKatalog = (): Record<Kategori, Katalog[]> => ({ 'Halı Türleri': [], 'Leke Çıkarma': [], 'Ek Hizmetler': [], 'Servis Ücretleri': [] })
const paraYaz = (deger: number | null) => deger === null ? 'Düzeltilmeli' : deger.toLocaleString('tr-TR', { style: 'currency', currency: 'TRY' })
const tutar = (value: string) => Number(value.replace(',', '.'))
const gecerliTutar = (value: string) => value.trim() !== '' && Number.isFinite(tutar(value)) && tutar(value) >= 0 && tutar(value) <= 9999999999.99 && /^\d+([.,]\d{1,2})?$/.test(value.trim())

function HaliFiyatYonetimi({ token, vendorId }: { token: string; vendorId: number }) {
  const [kategori, setKategori] = useState<Kategori>('Halı Türleri')
  const [veriler, setVeriler] = useState(bosVeriler)
  const [kataloglar, setKataloglar] = useState(bosKatalog)
  const [yuklemeHatasi, setYuklemeHatasi] = useState('')
  const [bilgi, setBilgi] = useState('')
  const [kategoriHatalari, setKategoriHatalari] = useState<Partial<Record<Kategori, string>>>({})
  const [yukleniyor, setYukleniyor] = useState(true)
  const [mesgul, setMesgul] = useState(false)
  const [yenile, setYenile] = useState(0)
  const [arama, setArama] = useState('')
  const [minimumSiparis, setMinimumSiparis] = useState('')
  const [formAcik, setFormAcik] = useState(false)
  const [duzenlenenId, setDuzenlenenId] = useState<number | null>(null)
  const [katalogId, setKatalogId] = useState('')
  const [fiyat, setFiyat] = useState('')
  const [birim, setBirim] = useState<FiyatBirimi>('m²')
  const [alisUcreti, setAlisUcreti] = useState('0')
  const [teslimUcreti, setTeslimUcreti] = useState('0')
  const [iadeUcreti, setIadeUcreti] = useState('0')

  useEffect(() => {
    let iptal = false
    Promise.all([
      Promise.allSettled(kategoriler.map(category => loadCategory(token, vendorId, category))),
      api<Firma>(`/api/vendors/${vendorId}`, token),
    ]).then(([sonuclar, firma]) => {
      if (iptal) return
      const yeniVeriler = bosVeriler(), yeniKatalog = bosKatalog()
      const hatalar: Partial<Record<Kategori, string>> = {}
      sonuclar.forEach((sonuc, index) => {
        const category = kategoriler[index]
        if (sonuc.status === 'fulfilled') {
          yeniVeriler[category] = sonuc.value.rows; yeniKatalog[category] = sonuc.value.catalog
        } else hatalar[category] = sonuc.reason instanceof Error ? sonuc.reason.message : 'Bu kategori alınamadı.'
      })
      setVeriler(yeniVeriler); setKataloglar(yeniKatalog); setKategoriHatalari(hatalar)
      setMinimumSiparis(String(firma.minimum_order_amount))
    }).catch((error: unknown) => {
      if (!iptal) setYuklemeHatasi(error instanceof Error ? error.message : 'Firma verileri alınamadı.')
    }).finally(() => { if (!iptal) setYukleniyor(false) })
    return () => { iptal = true }
  }, [token, vendorId, yenile])

  const filtrelenmis = veriler[kategori].filter((h) => h.ad.toLocaleLowerCase('tr-TR').includes(arama.toLocaleLowerCase('tr-TR')))
  const formKapat = () => { setFormAcik(false); setDuzenlenenId(null) }
  const yeniKayit = () => {
    setKatalogId(''); setFiyat(''); setAlisUcreti('0'); setTeslimUcreti('0'); setIadeUcreti('0')
    setBirim(kategori === 'Halı Türleri' ? 'm²' : kategori === 'Leke Çıkarma' ? 'Leke' : 'Sabit')
    setDuzenlenenId(null); setFormAcik(true); setBilgi('')
  }
  const duzenle = (hizmet: Hizmet) => {
    setKatalogId(String(hizmet.katalogId)); setFiyat(hizmet.fiyat === null ? '' : String(hizmet.fiyat)); setBirim(hizmet.birim)
    setAlisUcreti(String(hizmet.pickup_fee ?? '')); setTeslimUcreti(String(hizmet.delivery_fee ?? '')); setIadeUcreti(String(hizmet.return_fee ?? ''))
    setDuzenlenenId(hizmet.id); setFormAcik(true); setBilgi('')
  }
  const hataGoster = (error: unknown) => setYuklemeHatasi(error instanceof Error ? error.message : 'İşlem kaydedilemedi. Backend bağlantısını kontrol edin.')
  const kaydet = async () => {
    if (mesgul) return
    if (!katalogId || (kategori === 'Servis Ücretleri'
      ? ![alisUcreti, teslimUcreti, iadeUcreti].every(gecerliTutar)
      : !gecerliTutar(fiyat))) {
      setYuklemeHatasi('Bir tür/bölge seçin ve geçerli tutarlar girin.'); return
    }
    const islemKategorisi = kategori
    setMesgul(true); setYuklemeHatasi(''); setBilgi('')
    try {
      await savePrice(token, vendorId, islemKategorisi, duzenlenenId, {
        katalogId: Number(katalogId), fiyat: tutar(fiyat), birim,
        pickup_fee: tutar(alisUcreti), delivery_fee: tutar(teslimUcreti), return_fee: tutar(iadeUcreti),
      })
      formKapat()
      try {
        const sonuc = await loadCategory(token, vendorId, islemKategorisi)
        setVeriler(v => ({ ...v, [islemKategorisi]: sonuc.rows }))
        setKataloglar(v => ({ ...v, [islemKategorisi]: sonuc.catalog }))
      } catch (error) {
        setVeriler(v => ({ ...v, [islemKategorisi]: [] }))
        setKategoriHatalari(v => ({ ...v, [islemKategorisi]: 'Fiyat listesi yenilenemedi. ' + (error instanceof Error ? error.message : '') }))
      }
      setBilgi('Fiyat kaydedildi.')
    } catch (error) { hataGoster(error) } finally { setMesgul(false) }
  }
  const durumDegistir = async (id: number) => {
    const hizmet = veriler[kategori].find((h) => h.id === id)
    if (!hizmet || mesgul) return
    const islemKategorisi = kategori
    setMesgul(true); setYuklemeHatasi(''); setBilgi('')
    try {
      await setPriceStatus(token, vendorId, islemKategorisi, id, !hizmet.aktif)
      setVeriler((v) => ({ ...v, [islemKategorisi]: v[islemKategorisi].map((h) => h.id === id ? { ...h, aktif: !hizmet.aktif } : h) }))
      setBilgi('Durum kaydedildi.')
    } catch (error) { hataGoster(error) } finally { setMesgul(false) }
  }
  const sil = async (id: number) => {
    if (mesgul || !window.confirm('Bu fiyat kaydını kalıcı olarak silmek istiyor musunuz?')) return
    const islemKategorisi = kategori
    setMesgul(true); setYuklemeHatasi(''); setBilgi('')
    try {
      await deletePrice(token, vendorId, islemKategorisi, id)
      setVeriler((v) => ({ ...v, [islemKategorisi]: v[islemKategorisi].filter((h) => h.id !== id) }))
      setBilgi('Fiyat kaydı silindi.')
    } catch (error) { hataGoster(error) } finally { setMesgul(false) }
  }
  const minimumKaydet = async () => {
    if (mesgul) return
    if (!gecerliTutar(minimumSiparis)) { setYuklemeHatasi('Geçerli minimum sipariş tutarı girin.'); return }
    setMesgul(true); setYuklemeHatasi(''); setBilgi('')
    try {
      const firma = await saveMinimum(token, vendorId, tutar(minimumSiparis))
      setMinimumSiparis(String(firma.minimum_order_amount)); setBilgi('Minimum sipariş tutarı kaydedildi.')
    } catch (error) { hataGoster(error) } finally { setMesgul(false) }
  }

  const inputStili = {
    width: '100%',
    padding: 12,
    border: '1px solid #cbd5e1',
    borderRadius: 8,
    marginTop: 6,
    marginBottom: 16,
  }

  return (
    <section className="content-card">
      <h2>Halı ve Fiyat Yönetimi</h2>

      <p>
        Firmanızın halı türlerini, leke çıkarma ücretlerini,
        ek hizmetlerini ve servis bölgelerini yönetin.
      </p>

      <p>
        Fiyat değişiklikleri kaydedilir. Hizmet bölgesi silme işlemi kullanıma açık değilse bölgeyi pasifleştirebilirsiniz.
      </p>

      {yuklemeHatasi && !formAcik && <p role="alert">{yuklemeHatasi}</p>}
      {kategoriHatalari[kategori] && <p role="alert">{kategoriHatalari[kategori]}</p>}
      {bilgi && <p role="status">{bilgi}</p>}
      {yukleniyor && <p role="status">Fiyatlar yükleniyor...</p>}
      <button type="button" disabled={yukleniyor || mesgul} onClick={() => { setYukleniyor(true); setYuklemeHatasi(''); setBilgi(''); setYenile((v) => v + 1) }}>Verileri Yenile</button>

      <div style={{
        display: 'flex',
        gap: 10,
        flexWrap: 'wrap',
        marginBottom: 24,
      }}>
        {kategoriler.map((item) => (
          <button
            key={item}
            disabled={mesgul || yukleniyor}
            type="button"
            onClick={() => {
              setKategori(item)
              setYuklemeHatasi(''); setBilgi('')
              setArama('')
              formKapat()
            }}
            style={{
              padding: '11px 16px',
              border: 'none',
              borderRadius: 8,
              cursor: 'pointer',
              background: kategori === item ? '#00897b' : '#e2e8f0',
              color: kategori === item ? 'white' : '#334155',
            }}
          >
            {item}
          </button>
        ))}
      </div>

      <div style={{
        display: 'flex',
        gap: 12,
        flexWrap: 'wrap',
        marginBottom: 22,
      }}>
        <input
          type="text"
          placeholder="Hizmet veya bölge ara..."
          value={arama}
          onChange={(e) => setArama(e.target.value)}
          style={{
            ...inputStili,
            flex: 1,
            minWidth: 200,
            width: 'auto',
            margin: 0,
          }}
        />

        <button type="button" disabled={mesgul || yukleniyor || !!yuklemeHatasi || !!kategoriHatalari[kategori]} onClick={yeniKayit}>
          + Yeni Fiyat Ekle
        </button>
      </div>

      <div style={{ overflowX: 'auto' }}>
        <table style={{
          width: '100%',
          borderCollapse: 'collapse',
          textAlign: 'left',
        }}>
          <thead>
            <tr>
              {['Hizmet / Bölge', 'Fiyat', 'Birim', 'Durum', 'İşlemler'].map(
                (baslik) => (
                  <th key={baslik} style={{
                    padding: 12,
                    borderBottom: '1px solid #e2e8f0',
                  }}>
                    {baslik}
                  </th>
                )
              )}
            </tr>
          </thead>

          <tbody>
            {filtrelenmis.map((hizmet) => (
              <tr key={hizmet.id}>
                <td style={{ padding: 12 }}>{hizmet.ad}</td>
                <td style={{ padding: 12 }}>
                  {kategori === 'Servis Ücretleri' ? <>
                    Alış: {paraYaz(hizmet.pickup_fee ?? null)}<br />
                    Teslim: {paraYaz(hizmet.delivery_fee ?? null)}<br />
                    İade: {paraYaz(hizmet.return_fee ?? null)}
                  </> : paraYaz(hizmet.fiyat)}
                </td>
                <td style={{ padding: 12 }}>{hizmet.birim}</td>
                <td style={{ padding: 12 }}>
                  {hizmet.aktif ? 'Aktif' : 'Pasif'}
                </td>
                <td style={{ padding: 12 }}>
                  <div style={{
                    display: 'flex',
                    gap: 8,
                    flexWrap: 'wrap',
                  }}>
                    <button
                      type="button"
                      disabled={mesgul || yukleniyor}
                      onClick={() => duzenle(hizmet)}
                    >
                      Düzenle
                    </button>

                    <button
                      type="button"
                      disabled={mesgul || yukleniyor}
                      onClick={() => durumDegistir(hizmet.id)}
                    >
                      {hizmet.aktif ? 'Pasifleştir' : 'Aktifleştir'}
                    </button>

                    <button
                      type="button"
                      disabled={mesgul || yukleniyor}
                      onClick={() => sil(hizmet.id)}
                    >
                      Sil
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {!yukleniyor && !kategoriHatalari[kategori] && !yuklemeHatasi && filtrelenmis.length === 0 && (
          <p style={{ padding: 24, textAlign: 'center' }}>
            Kayıt bulunamadı.
          </p>
        )}
      </div>

      <div style={{
        marginTop: 30,
        padding: 20,
        background: '#f8fafc',
        borderRadius: 12,
      }}>
        <h3>Firma Minimum Sipariş Tutarı</h3>

        <p>
          Firmanızın kendi minimum sipariş tutarı.
        </p>

        <input
          type="number"
          min="0"
          value={minimumSiparis}
          onChange={(e) => setMinimumSiparis(e.target.value)}
          aria-label="Minimum sipariş tutarı"
          style={{ ...inputStili, maxWidth: 200 }}
        />

        <button type="button" disabled={mesgul || yukleniyor || minimumSiparis === ''} onClick={minimumKaydet}>Minimum Tutarı Kaydet</button>

        <p style={{ fontSize: 13 }}>
          Minimum tutar firma ayarı olarak kaydedilir.
        </p>
      </div>

      {formAcik && (
        <div style={{
          position: 'fixed',
          inset: 0,
          background: 'rgba(15,23,42,0.55)',
          display: 'flex',
          justifyContent: 'center',
          alignItems: 'center',
          padding: 20,
          zIndex: 1000,
        }}>
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Fiyat Düzenleme Formu"
            style={{
              width: '100%',
              maxWidth: 450,
              background: 'white',
              padding: 28,
              borderRadius: 14,
            }}
          >
            {yuklemeHatasi && <p role="alert">{yuklemeHatasi}</p>}
            <h2>
              {duzenlenenId === null
                ? 'Yeni Fiyat Kaydı'
                : 'Fiyat Düzenle'}
            </h2>

            <label htmlFor="hizmet-ad">Hizmet / Bölge Adı</label>
            <select id="hizmet-ad" value={katalogId} disabled={duzenlenenId !== null || mesgul}
              onChange={(e) => setKatalogId(e.target.value)} style={inputStili}>
              <option value="">Seçin...</option>
              {kataloglar[kategori].filter((item) => duzenlenenId !== null || !veriler[kategori].some((h) => h.katalogId === item.id))
                .map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
              {duzenlenenId !== null && !kataloglar[kategori].some((item) => String(item.id) === katalogId) &&
                <option value={katalogId}>{veriler[kategori].find((h) => h.id === duzenlenenId)?.ad}</option>}
            </select>
            {kataloglar[kategori].length === 0 && <p>Bu kategori için kullanılabilir katalog kaydı yok.</p>}

            {kategori === 'Servis Ücretleri' ? <>
              <label htmlFor="alis-ucreti">Alış Ücreti (₺)</label>
              <input id="alis-ucreti" type="number" min="0" step="0.01" value={alisUcreti} onChange={(e) => setAlisUcreti(e.target.value)} style={inputStili} />
              <label htmlFor="teslim-ucreti">Teslim Ücreti (₺)</label>
              <input id="teslim-ucreti" type="number" min="0" step="0.01" value={teslimUcreti} onChange={(e) => setTeslimUcreti(e.target.value)} style={inputStili} />
              <label htmlFor="iade-ucreti">İade Ücreti (₺)</label>
              <input id="iade-ucreti" type="number" min="0" step="0.01" value={iadeUcreti} onChange={(e) => setIadeUcreti(e.target.value)} style={inputStili} />
            </> : <>
            <label htmlFor="hizmet-fiyat">Fiyat (₺)</label>
            <input
              id="hizmet-fiyat"
              type="number"
              min="0"
              step="0.01"
              value={fiyat}
              onChange={(e) => setFiyat(e.target.value)}
              style={inputStili}
            />

            <label htmlFor="hizmet-birim">Fiyatlandırma Birimi</label>
            <select
              disabled={kategori === 'Halı Türleri' || mesgul}
              id="hizmet-birim"
              value={birim}
              onChange={(e) =>
                setBirim(e.target.value as FiyatBirimi)
              }
              style={inputStili}
            >
              <option value="m²">m² Başına</option>
              <option value="Adet">Adet Başına</option>
              <option value="Leke">Leke Başına</option>
              <option value="Sabit">Sabit Ücret</option>
            </select>

            </>}

            <div style={{ display: 'flex', gap: 10 }}>
              <button type="button" disabled={mesgul} onClick={kaydet}>
                Kaydet
              </button>

              <button type="button" disabled={mesgul} onClick={formKapat}>
                İptal
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  )
}

export default HaliFiyatYonetimi