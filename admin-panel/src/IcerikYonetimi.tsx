import { useState } from 'react'

type Kategori =
  | 'Halı Türleri'
  | 'Leke Türleri'
  | 'Ek Hizmetler'
  | 'Hizmet Bölgeleri'

type Icerik = {
  id: number
  ad: string
  aciklama: string
}

type IcerikVerileri = Record<Kategori, Icerik[]>

const kategoriler: Kategori[] = [
  'Halı Türleri',
  'Leke Türleri',
  'Ek Hizmetler',
  'Hizmet Bölgeleri',
]

const baslangicVerileri: IcerikVerileri = {
  'Halı Türleri': [
    { id: 1, ad: 'Yün Halı', aciklama: 'Yün malzemeden üretilen halılar' },
    { id: 2, ad: 'Shaggy Halı', aciklama: 'Uzun tüylü halılar' },
    { id: 3, ad: 'Makine Halısı', aciklama: 'Makine dokuması halılar' },
  ],
  'Leke Türleri': [
    { id: 1, ad: 'Çay', aciklama: 'Çay lekesi' },
    { id: 2, ad: 'Kahve', aciklama: 'Kahve lekesi' },
    { id: 3, ad: 'Yağ', aciklama: 'Yağ lekesi' },
    { id: 4, ad: 'Mürekkep', aciklama: 'Mürekkep lekesi' },
  ],
  'Ek Hizmetler': [
    {
      id: 1,
      ad: 'Profesyonel Leke Çıkarma',
      aciklama: 'Standart yıkamadan ayrı leke çıkarma hizmeti',
    },
    {
      id: 2,
      ad: 'Antibakteriyel Yıkama',
      aciklama: 'Ek antibakteriyel işlem',
    },
    {
      id: 3,
      ad: 'Koku Giderme',
      aciklama: 'Koku giderme işlemi',
    },
  ],
  'Hizmet Bölgeleri': [
    { id: 1, ad: 'Ataşehir', aciklama: 'İstanbul' },
    { id: 2, ad: 'Kadıköy', aciklama: 'İstanbul' },
    { id: 3, ad: 'Üsküdar', aciklama: 'İstanbul' },
  ],
}

function IcerikYonetimi() {
  const [aktifKategori, setAktifKategori] =
    useState<Kategori>('Halı Türleri')

  const [veriler, setVeriler] =
    useState<IcerikVerileri>(baslangicVerileri)

  const [arama, setArama] = useState('')
  const [formAcik, setFormAcik] = useState(false)
  const [duzenlenenId, setDuzenlenenId] = useState<number | null>(null)
  const [ad, setAd] = useState('')
  const [aciklama, setAciklama] = useState('')

  const kayitlar = veriler[aktifKategori]

  const filtrelenmisKayitlar = kayitlar.filter((kayit) => {
    const aranan = arama.toLocaleLowerCase('tr-TR')

    return (
      kayit.ad.toLocaleLowerCase('tr-TR').includes(aranan) ||
      kayit.aciklama.toLocaleLowerCase('tr-TR').includes(aranan)
    )
  })

  const formKapat = () => {
    setFormAcik(false)
    setDuzenlenenId(null)
    setAd('')
    setAciklama('')
  }

  const yeniKayitAc = () => {
    setDuzenlenenId(null)
    setAd('')
    setAciklama('')
    setFormAcik(true)
  }

  const duzenle = (kayit: Icerik) => {
    setDuzenlenenId(kayit.id)
    setAd(kayit.ad)
    setAciklama(kayit.aciklama)
    setFormAcik(true)
  }

  const kaydet = () => {
    if (!ad.trim()) {
      alert('Lütfen kayıt adını girin.')
      return
    }

    setVeriler((onceki) => {
      const mevcut = onceki[aktifKategori]

      const yeniListe =
        duzenlenenId === null
          ? [
              ...mevcut,
              {
                id: Math.max(0, ...mevcut.map((k) => k.id)) + 1,
                ad: ad.trim(),
                aciklama: aciklama.trim(),
              },
            ]
          : mevcut.map((kayit) =>
              kayit.id === duzenlenenId
                ? {
                    ...kayit,
                    ad: ad.trim(),
                    aciklama: aciklama.trim(),
                  }
                : kayit
            )

      return {
        ...onceki,
        [aktifKategori]: yeniListe,
      }
    })

    formKapat()
  }

  const sil = (id: number) => {
    if (!window.confirm('Bu kaydı silmek istediğinize emin misiniz?')) {
      return
    }

    setVeriler((onceki) => ({
      ...onceki,
      [aktifKategori]: onceki[aktifKategori].filter(
        (kayit) => kayit.id !== id
      ),
    }))
  }

  const butonStili = {
    padding: '9px 15px',
    border: 'none',
    borderRadius: 8,
    cursor: 'pointer',
  }

  return (
    <section className="content-card">
      <h2>İçerik Yönetimi</h2>

      <p>
        Halı türlerini, leke kategorilerini, ek hizmetleri
        ve hizmet bölgelerini yönetin.
      </p>

      <p>
        <strong>Demo:</strong> Değişiklikler henüz backend'e
        kaydedilmiyor. Sayfa yenilenirse başlangıç verileri geri gelir.
      </p>

      <div
        style={{
          display: 'flex',
          gap: 10,
          flexWrap: 'wrap',
          marginBottom: 24,
        }}
      >
        {kategoriler.map((kategori) => (
          <button
            key={kategori}
            type="button"
            onClick={() => {
              setAktifKategori(kategori)
              setArama('')
              formKapat()
            }}
            style={{
              ...butonStili,
              background:
                aktifKategori === kategori ? '#2563eb' : '#e2e8f0',
              color:
                aktifKategori === kategori ? 'white' : '#334155',
            }}
          >
            {kategori}
          </button>
        ))}
      </div>

      <div
        style={{
          display: 'flex',
          gap: 12,
          flexWrap: 'wrap',
          marginBottom: 20,
        }}
      >
        <input
          type="text"
          placeholder="Kayıt ara..."
          value={arama}
          onChange={(e) => setArama(e.target.value)}
          style={{
            flex: 1,
            minWidth: 200,
            padding: 12,
            border: '1px solid #cbd5e1',
            borderRadius: 8,
          }}
        />

        <button
          type="button"
          onClick={yeniKayitAc}
          style={{
            ...butonStili,
            background: '#2563eb',
            color: 'white',
          }}
        >
          + Yeni Kayıt Ekle
        </button>
      </div>

      <div style={{ overflowX: 'auto' }}>
        <table
          style={{
            width: '100%',
            borderCollapse: 'collapse',
            textAlign: 'left',
          }}
        >
          <thead>
            <tr>
              <th style={{ padding: 12 }}>Ad</th>
              <th style={{ padding: 12 }}>Açıklama</th>
              <th style={{ padding: 12 }}>İşlemler</th>
            </tr>
          </thead>

          <tbody>
            {filtrelenmisKayitlar.map((kayit) => (
              <tr key={kayit.id}>
                <td
                  style={{
                    padding: 12,
                    borderTop: '1px solid #e2e8f0',
                  }}
                >
                  {kayit.ad}
                </td>

                <td
                  style={{
                    padding: 12,
                    borderTop: '1px solid #e2e8f0',
                  }}
                >
                  {kayit.aciklama}
                </td>

                <td
                  style={{
                    padding: 12,
                    borderTop: '1px solid #e2e8f0',
                  }}
                >
                  <div
                    style={{
                      display: 'flex',
                      gap: 8,
                      flexWrap: 'wrap',
                    }}
                  >
                    <button
                      type="button"
                      onClick={() => duzenle(kayit)}
                      style={butonStili}
                    >
                      Düzenle
                    </button>

                    <button
                      type="button"
                      onClick={() => sil(kayit.id)}
                      style={butonStili}
                    >
                      Sil
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {filtrelenmisKayitlar.length === 0 && (
          <p style={{ padding: 20, textAlign: 'center' }}>
            Kayıt bulunamadı.
          </p>
        )}
      </div>

      {formAcik && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(15,23,42,0.55)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: 20,
            zIndex: 1000,
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label="İçerik Kayıt Formu"
            style={{
              background: 'white',
              padding: 28,
              borderRadius: 14,
              width: '100%',
              maxWidth: 450,
            }}
          >
            <h2>
              {duzenlenenId === null
                ? 'Yeni Kayıt Ekle'
                : 'Kaydı Düzenle'}
            </h2>

            <p>Kategori: {aktifKategori}</p>

            <label
              htmlFor="icerik-ad"
              style={{ display: 'block', marginBottom: 6 }}
            >
              Ad
            </label>

            <input
              id="icerik-ad"
              value={ad}
              onChange={(e) => setAd(e.target.value)}
              style={{
                width: '100%',
                padding: 12,
                border: '1px solid #cbd5e1',
                borderRadius: 8,
                marginBottom: 16,
              }}
            />

            <label
              htmlFor="icerik-aciklama"
              style={{ display: 'block', marginBottom: 6 }}
            >
              Açıklama
            </label>

            <textarea
              id="icerik-aciklama"
              value={aciklama}
              onChange={(e) => setAciklama(e.target.value)}
              rows={3}
              style={{
                width: '100%',
                padding: 12,
                border: '1px solid #cbd5e1',
                borderRadius: 8,
                marginBottom: 18,
              }}
            />

            <div style={{ display: 'flex', gap: 10 }}>
              <button
                type="button"
                onClick={kaydet}
                style={{
                  ...butonStili,
                  background: '#2563eb',
                  color: 'white',
                }}
              >
                Kaydet
              </button>

              <button
                type="button"
                onClick={formKapat}
                style={butonStili}
              >
                İptal
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  )
}

export default IcerikYonetimi