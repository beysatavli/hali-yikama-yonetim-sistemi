import { useState } from 'react'

type Kategori =
  | 'Halı Türleri'
  | 'Leke Çıkarma'
  | 'Ek Hizmetler'
  | 'Servis Ücretleri'

type FiyatBirimi = 'm²' | 'Adet' | 'Leke' | 'Sabit'

type Hizmet = {
  id: number
  ad: string
  fiyat: number
  birim: FiyatBirimi
  aktif: boolean
}

const kategoriler: Kategori[] = [
  'Halı Türleri',
  'Leke Çıkarma',
  'Ek Hizmetler',
  'Servis Ücretleri',
]

const ornekVeriler: Record<Kategori, Hizmet[]> = {
  'Halı Türleri': [
    {
      id: 1,
      ad: 'Yün Halı',
      fiyat: 120,
      birim: 'm²',
      aktif: true,
    },
    {
      id: 2,
      ad: 'Shaggy Halı',
      fiyat: 150,
      birim: 'm²',
      aktif: true,
    },
    {
      id: 3,
      ad: 'Makine Halısı',
      fiyat: 90,
      birim: 'm²',
      aktif: true,
    },
  ],
  'Leke Çıkarma': [
    {
      id: 1,
      ad: 'Çay Lekesi',
      fiyat: 100,
      birim: 'Leke',
      aktif: true,
    },
    {
      id: 2,
      ad: 'Kahve Lekesi',
      fiyat: 150,
      birim: 'Leke',
      aktif: true,
    },
    {
      id: 3,
      ad: 'Yağ Lekesi',
      fiyat: 180,
      birim: 'Leke',
      aktif: true,
    },
  ],
  'Ek Hizmetler': [
    {
      id: 1,
      ad: 'Antibakteriyel Yıkama',
      fiyat: 100,
      birim: 'Adet',
      aktif: true,
    },
    {
      id: 2,
      ad: 'Koku Giderme',
      fiyat: 80,
      birim: 'Adet',
      aktif: true,
    },
    {
      id: 3,
      ad: 'Hassas Yıkama',
      fiyat: 75,
      birim: 'm²',
      aktif: true,
    },
  ],
  'Servis Ücretleri': [
    {
      id: 1,
      ad: 'Ataşehir',
      fiyat: 50,
      birim: 'Sabit',
      aktif: true,
    },
    {
      id: 2,
      ad: 'Kadıköy',
      fiyat: 75,
      birim: 'Sabit',
      aktif: true,
    },
    {
      id: 3,
      ad: 'Üsküdar',
      fiyat: 60,
      birim: 'Sabit',
      aktif: true,
    },
  ],
}

const paraYaz = (deger: number) =>
  deger.toLocaleString('tr-TR', {
    style: 'currency',
    currency: 'TRY',
  })

function HaliFiyatYonetimi() {
  const [kategori, setKategori] = useState<Kategori>('Halı Türleri')
  const [veriler, setVeriler] = useState(ornekVeriler)
  const [arama, setArama] = useState('')
  const [minimumSiparis, setMinimumSiparis] = useState('250')
  const [formAcik, setFormAcik] = useState(false)
  const [duzenlenenId, setDuzenlenenId] = useState<number | null>(null)

  const [ad, setAd] = useState('')
  const [fiyat, setFiyat] = useState('')
  const [birim, setBirim] = useState<FiyatBirimi>('m²')

  const filtrelenmis = veriler[kategori].filter((hizmet) =>
    hizmet.ad
      .toLocaleLowerCase('tr-TR')
      .includes(arama.toLocaleLowerCase('tr-TR'))
  )

  const formKapat = () => {
    setFormAcik(false)
    setDuzenlenenId(null)
  }

  const yeniKayit = () => {
    setAd('')
    setFiyat('')
    setBirim(kategori === 'Halı Türleri' ? 'm²' : 'Sabit')
    setDuzenlenenId(null)
    setFormAcik(true)
  }

  const duzenle = (hizmet: Hizmet) => {
    setAd(hizmet.ad)
    setFiyat(String(hizmet.fiyat))
    setBirim(hizmet.birim)
    setDuzenlenenId(hizmet.id)
    setFormAcik(true)
  }

  const kaydet = () => {
    const sayisalFiyat = Number(fiyat.replace(',', '.'))

    if (
      !ad.trim() ||
      !fiyat.trim() ||
      !Number.isFinite(sayisalFiyat) ||
      sayisalFiyat < 0
    ) {
      alert('Geçerli bir hizmet adı ve fiyat girin.')
      return
    }

    setVeriler((onceki) => {
      const mevcut = onceki[kategori]

      const yeniKayit: Hizmet = {
        id:
          duzenlenenId ??
          Math.max(0, ...mevcut.map((h) => h.id)) + 1,
        ad: ad.trim(),
        fiyat: sayisalFiyat,
        birim,
        aktif:
          duzenlenenId === null
            ? true
            : mevcut.find((h) => h.id === duzenlenenId)?.aktif ?? true,
      }

      return {
        ...onceki,
        [kategori]:
          duzenlenenId === null
            ? [...mevcut, yeniKayit]
            : mevcut.map((h) =>
                h.id === duzenlenenId ? yeniKayit : h
              ),
      }
    })

    formKapat()
  }

  const durumDegistir = (id: number) => {
    setVeriler((onceki) => ({
      ...onceki,
      [kategori]: onceki[kategori].map((hizmet) =>
        hizmet.id === id
          ? { ...hizmet, aktif: !hizmet.aktif }
          : hizmet
      ),
    }))
  }

  const sil = (id: number) => {
    if (!window.confirm('Bu fiyat kaydını silmek istiyor musunuz?')) {
      return
    }

    setVeriler((onceki) => ({
      ...onceki,
      [kategori]: onceki[kategori].filter((h) => h.id !== id),
    }))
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
        <strong>Demo:</strong> Fiyatlar örnektir.
        Değişiklikler henüz backend'e kaydedilmiyor.
      </p>

      <div style={{
        display: 'flex',
        gap: 10,
        flexWrap: 'wrap',
        marginBottom: 24,
      }}>
        {kategoriler.map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => {
              setKategori(item)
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

        <button type="button" onClick={yeniKayit}>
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
                  {paraYaz(hizmet.fiyat)}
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
                      onClick={() => duzenle(hizmet)}
                    >
                      Düzenle
                    </button>

                    <button
                      type="button"
                      onClick={() => durumDegistir(hizmet.id)}
                    >
                      {hizmet.aktif ? 'Pasifleştir' : 'Aktifleştir'}
                    </button>

                    <button
                      type="button"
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

        {filtrelenmis.length === 0 && (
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
        <h3>Minimum Sipariş Tutarı</h3>

        <p>
          Firmanın kabul edeceği minimum sipariş tutarı.
        </p>

        <input
          type="number"
          min="0"
          value={minimumSiparis}
          onChange={(e) => setMinimumSiparis(e.target.value)}
          aria-label="Minimum sipariş tutarı"
          style={{ ...inputStili, maxWidth: 200 }}
        />

        <p style={{ fontSize: 13 }}>
          Mevcut demo değeri: {minimumSiparis} ₺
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
            <h2>
              {duzenlenenId === null
                ? 'Yeni Fiyat Kaydı'
                : 'Fiyat Düzenle'}
            </h2>

            <label htmlFor="hizmet-ad">Hizmet / Bölge Adı</label>
            <input
              id="hizmet-ad"
              value={ad}
              onChange={(e) => setAd(e.target.value)}
              style={inputStili}
            />

            <label htmlFor="hizmet-fiyat">Fiyat (₺)</label>
            <input
              id="hizmet-fiyat"
              type="number"
              min="0"
              value={fiyat}
              onChange={(e) => setFiyat(e.target.value)}
              style={inputStili}
            />

            <label htmlFor="hizmet-birim">Fiyatlandırma Birimi</label>
            <select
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

            <div style={{ display: 'flex', gap: 10 }}>
              <button type="button" onClick={kaydet}>
                Kaydet
              </button>

              <button type="button" onClick={formKapat}>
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