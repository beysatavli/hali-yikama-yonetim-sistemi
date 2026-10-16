import { useState } from 'react'

type Sekme = 'Kampanyalar' | 'Bildirim Şablonları'

type Kampanya = {
  id: number
  baslik: string
  aciklama: string
  indirim: number
  baslangic: string
  bitis: string
  durum: 'Aktif' | 'Pasif'
}

type Bildirim = {
  id: number
  baslik: string
  mesaj: string
  tur: 'Sipariş' | 'Ödeme' | 'Teslimat' | 'Genel'
}

const ornekKampanyalar: Kampanya[] = [
  {
    id: 1,
    baslik: 'Hoş Geldin Kampanyası',
    aciklama: 'Yeni müşterilere özel indirim',
    indirim: 15,
    baslangic: '2026-10-01',
    bitis: '2026-12-31',
    durum: 'Aktif',
  },
  {
    id: 2,
    baslik: 'Sonbahar İndirimi',
    aciklama: 'Sezonluk halı yıkama kampanyası',
    indirim: 10,
    baslangic: '2026-09-01',
    bitis: '2026-11-30',
    durum: 'Pasif',
  },
]

const ornekBildirimler: Bildirim[] = [
  {
    id: 1,
    baslik: 'Sipariş Onaylandı',
    mesaj: 'Siparişiniz onaylandı. İşlem sürecini uygulamadan takip edebilirsiniz.',
    tur: 'Sipariş',
  },
  {
    id: 2,
    baslik: 'Ödeme Alındı',
    mesaj: 'Ödemeniz başarıyla alındı.',
    tur: 'Ödeme',
  },
  {
    id: 3,
    baslik: 'Teslimata Hazır',
    mesaj: 'Halılarınız teslimata hazır.',
    tur: 'Teslimat',
  },
]

const inputStili = {
  width: '100%',
  padding: 11,
  border: '1px solid #cbd5e1',
  borderRadius: 8,
  marginTop: 6,
  marginBottom: 14,
  fontFamily: 'inherit',
}

const butonStili = {
  padding: '9px 14px',
  borderRadius: 8,
  border: '1px solid #cbd5e1',
  cursor: 'pointer',
}

function KampanyaBildirimYonetimi() {
  const [sekme, setSekme] = useState<Sekme>('Kampanyalar')
  const [kampanyalar, setKampanyalar] =
    useState<Kampanya[]>(ornekKampanyalar)
  const [bildirimler, setBildirimler] =
    useState<Bildirim[]>(ornekBildirimler)

  const [arama, setArama] = useState('')
  const [durumFiltresi, setDurumFiltresi] = useState('Tümü')
  const [formAcik, setFormAcik] = useState(false)
  const [duzenlenenId, setDuzenlenenId] = useState<number | null>(null)

  const [baslik, setBaslik] = useState('')
  const [aciklama, setAciklama] = useState('')
  const [indirim, setIndirim] = useState('10')
  const [baslangic, setBaslangic] = useState('')
  const [bitis, setBitis] = useState('')
  const [durum, setDurum] = useState<Kampanya['durum']>('Aktif')
  const [bildirimTuru, setBildirimTuru] =
    useState<Bildirim['tur']>('Genel')

  const formKapat = () => {
    setFormAcik(false)
    setDuzenlenenId(null)
  }

  const yeniKayit = () => {
    setDuzenlenenId(null)
    setBaslik('')
    setAciklama('')
    setIndirim('10')
    setBaslangic('')
    setBitis('')
    setDurum('Aktif')
    setBildirimTuru('Genel')
    setFormAcik(true)
  }

  const kampanyaDuzenle = (kampanya: Kampanya) => {
    setDuzenlenenId(kampanya.id)
    setBaslik(kampanya.baslik)
    setAciklama(kampanya.aciklama)
    setIndirim(String(kampanya.indirim))
    setBaslangic(kampanya.baslangic)
    setBitis(kampanya.bitis)
    setDurum(kampanya.durum)
    setFormAcik(true)
  }

  const bildirimDuzenle = (bildirim: Bildirim) => {
    setDuzenlenenId(bildirim.id)
    setBaslik(bildirim.baslik)
    setAciklama(bildirim.mesaj)
    setBildirimTuru(bildirim.tur)
    setFormAcik(true)
  }

  const kaydet = () => {
    if (!baslik.trim() || !aciklama.trim()) {
      alert('Lütfen başlık ve açıklama alanlarını doldurun.')
      return
    }

    if (sekme === 'Kampanyalar') {
      const oran = Number(indirim)

      if (
        !Number.isFinite(oran) ||
        oran < 0 ||
        oran > 100 ||
        !baslangic ||
        !bitis
      ) {
        alert('Geçerli indirim oranı ve tarihleri girin.')
        return
      }

      if (baslangic > bitis) {
        alert('Bitiş tarihi başlangıçtan önce olamaz.')
        return
      }

      setKampanyalar((onceki) => {
        const kayit: Kampanya = {
          id:
            duzenlenenId ??
            Math.max(0, ...onceki.map((k) => k.id)) + 1,
          baslik: baslik.trim(),
          aciklama: aciklama.trim(),
          indirim: oran,
          baslangic,
          bitis,
          durum,
        }

        return duzenlenenId === null
          ? [...onceki, kayit]
          : onceki.map((k) =>
              k.id === duzenlenenId ? kayit : k
            )
      })
    } else {
      setBildirimler((onceki) => {
        const kayit: Bildirim = {
          id:
            duzenlenenId ??
            Math.max(0, ...onceki.map((b) => b.id)) + 1,
          baslik: baslik.trim(),
          mesaj: aciklama.trim(),
          tur: bildirimTuru,
        }

        return duzenlenenId === null
          ? [...onceki, kayit]
          : onceki.map((b) =>
              b.id === duzenlenenId ? kayit : b
            )
      })
    }

    formKapat()
  }

  const kampanyaSil = (id: number) => {
    if (!window.confirm('Bu kampanyayı silmek istiyor musunuz?')) {
      return
    }

    setKampanyalar((onceki) =>
      onceki.filter((k) => k.id !== id)
    )
  }

  const bildirimSil = (id: number) => {
    if (!window.confirm('Bu bildirim şablonunu silmek istiyor musunuz?')) {
      return
    }

    setBildirimler((onceki) =>
      onceki.filter((b) => b.id !== id)
    )
  }

  const kampanyaDurumDegistir = (id: number) => {
    setKampanyalar((onceki) =>
      onceki.map((k) =>
        k.id === id
          ? { ...k, durum: k.durum === 'Aktif' ? 'Pasif' : 'Aktif' }
          : k
      )
    )
  }

  const aranan = arama.toLocaleLowerCase('tr-TR')

  const filtrelenmisKampanyalar = kampanyalar.filter(
    (k) =>
      (k.baslik.toLocaleLowerCase('tr-TR').includes(aranan) ||
        k.aciklama.toLocaleLowerCase('tr-TR').includes(aranan)) &&
      (durumFiltresi === 'Tümü' || k.durum === durumFiltresi)
  )

  const filtrelenmisBildirimler = bildirimler.filter(
    (b) =>
      (b.baslik.toLocaleLowerCase('tr-TR').includes(aranan) ||
        b.mesaj.toLocaleLowerCase('tr-TR').includes(aranan)) &&
      (durumFiltresi === 'Tümü' || b.tur === durumFiltresi)
  )

  return (
    <section className="content-card">
      <h2>Kampanyalar ve Bildirimler</h2>

      <p>
        Kampanya kayıtlarını ve sistem bildirim şablonlarını yönetin.
      </p>

      <p>
        <strong>Demo:</strong> Değişiklikler yalnızca bu ekranın
        geçici verilerinde tutulur. Gerçek bildirim gönderilmez.
      </p>

      <div
        style={{
          display: 'flex',
          gap: 10,
          flexWrap: 'wrap',
          marginBottom: 24,
        }}
      >
        {(['Kampanyalar', 'Bildirim Şablonları'] as const).map(
          (s) => (
            <button
              key={s}
              type="button"
              onClick={() => {
                setSekme(s)
                setArama('')
                setDurumFiltresi('Tümü')
                formKapat()
              }}
              style={{
                ...butonStili,
                background: sekme === s ? '#2563eb' : '#e2e8f0',
                color: sekme === s ? 'white' : '#334155',
              }}
            >
              {s}
            </button>
          )
        )}
      </div>

      <div
        style={{
          display: 'flex',
          gap: 12,
          flexWrap: 'wrap',
          marginBottom: 24,
        }}
      >
        <input
          value={arama}
          onChange={(e) => setArama(e.target.value)}
          placeholder="Başlık veya açıklama ara..."
          style={{
            ...inputStili,
            flex: 1,
            minWidth: 200,
            width: 'auto',
            margin: 0,
          }}
        />

        <select
          value={durumFiltresi}
          onChange={(e) => setDurumFiltresi(e.target.value)}
          style={{
            ...inputStili,
            width: 'auto',
            margin: 0,
          }}
        >
          <option value="Tümü">Tümü</option>

          {sekme === 'Kampanyalar' ? (
            <>
              <option value="Aktif">Aktif</option>
              <option value="Pasif">Pasif</option>
            </>
          ) : (
            <>
              <option value="Sipariş">Sipariş</option>
              <option value="Ödeme">Ödeme</option>
              <option value="Teslimat">Teslimat</option>
              <option value="Genel">Genel</option>
            </>
          )}
        </select>

        <button
          type="button"
          onClick={yeniKayit}
          style={{
            ...butonStili,
            background: '#2563eb',
            color: 'white',
          }}
        >
          + Yeni Ekle
        </button>
      </div>

      <div style={{ overflowX: 'auto' }}>
        {sekme === 'Kampanyalar' ? (
          <table
            style={{
              width: '100%',
              borderCollapse: 'collapse',
              textAlign: 'left',
            }}
          >
            <thead>
              <tr>
                {[
                  'Kampanya',
                  'İndirim',
                  'Başlangıç',
                  'Bitiş',
                  'Durum',
                  'İşlemler',
                ].map((baslik) => (
                  <th key={baslik} style={{ padding: 12 }}>
                    {baslik}
                  </th>
                ))}
              </tr>
            </thead>

            <tbody>
              {filtrelenmisKampanyalar.map((k) => (
                <tr key={k.id}>
                  <td style={{ padding: 12 }}>
                    <strong>{k.baslik}</strong>
                    <div style={{ color: '#64748b', fontSize: 12 }}>
                      {k.aciklama}
                    </div>
                  </td>

                  <td style={{ padding: 12 }}>%{k.indirim}</td>
                  <td style={{ padding: 12 }}>{k.baslangic}</td>
                  <td style={{ padding: 12 }}>{k.bitis}</td>
                  <td style={{ padding: 12 }}>{k.durum}</td>

                  <td style={{ padding: 12 }}>
                    <div
                      style={{
                        display: 'flex',
                        gap: 7,
                        flexWrap: 'wrap',
                      }}
                    >
                      <button
                        onClick={() => kampanyaDuzenle(k)}
                        style={butonStili}
                      >
                        Düzenle
                      </button>

                      <button
                        onClick={() => kampanyaDurumDegistir(k.id)}
                        style={butonStili}
                      >
                        {k.durum === 'Aktif'
                          ? 'Pasifleştir'
                          : 'Aktifleştir'}
                      </button>

                      <button
                        onClick={() => kampanyaSil(k.id)}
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
        ) : (
          <table
            style={{
              width: '100%',
              borderCollapse: 'collapse',
              textAlign: 'left',
            }}
          >
            <thead>
              <tr>
                {['Başlık', 'Tür', 'Mesaj', 'İşlemler'].map(
                  (baslik) => (
                    <th key={baslik} style={{ padding: 12 }}>
                      {baslik}
                    </th>
                  )
                )}
              </tr>
            </thead>

            <tbody>
              {filtrelenmisBildirimler.map((b) => (
                <tr key={b.id}>
                  <td style={{ padding: 12 }}>{b.baslik}</td>
                  <td style={{ padding: 12 }}>{b.tur}</td>
                  <td style={{ padding: 12 }}>{b.mesaj}</td>

                  <td style={{ padding: 12 }}>
                    <div
                      style={{
                        display: 'flex',
                        gap: 7,
                        flexWrap: 'wrap',
                      }}
                    >
                      <button
                        onClick={() => bildirimDuzenle(b)}
                        style={butonStili}
                      >
                        Düzenle
                      </button>

                      <button
                        onClick={() => bildirimSil(b.id)}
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
        )}

        {(sekme === 'Kampanyalar'
          ? filtrelenmisKampanyalar.length === 0
          : filtrelenmisBildirimler.length === 0) && (
          <p style={{ padding: 24, textAlign: 'center' }}>
            Aramanıza uygun kayıt bulunamadı.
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
            justifyContent: 'center',
            alignItems: 'center',
            padding: 20,
            zIndex: 1000,
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Kampanya veya Bildirim Formu"
            style={{
              background: 'white',
              padding: 28,
              borderRadius: 14,
              width: '100%',
              maxWidth: 500,
              maxHeight: '90vh',
              overflowY: 'auto',
            }}
          >
            <h2>
              {duzenlenenId === null ? 'Yeni Kayıt' : 'Kaydı Düzenle'}
            </h2>

            <label htmlFor="kampanya-baslik">Başlık</label>
            <input
              id="kampanya-baslik"
              value={baslik}
              onChange={(e) => setBaslik(e.target.value)}
              style={inputStili}
            />

            <label htmlFor="kampanya-aciklama">
              {sekme === 'Kampanyalar' ? 'Açıklama' : 'Bildirim Mesajı'}
            </label>
            <textarea
              id="kampanya-aciklama"
              value={aciklama}
              onChange={(e) => setAciklama(e.target.value)}
              rows={3}
              style={inputStili}
            />

            {sekme === 'Kampanyalar' ? (
              <>
                <label htmlFor="kampanya-indirim">
                  İndirim Oranı (%)
                </label>
                <input
                  id="kampanya-indirim"
                  type="number"
                  min="0"
                  max="100"
                  value={indirim}
                  onChange={(e) => setIndirim(e.target.value)}
                  style={inputStili}
                />

                <label htmlFor="kampanya-baslangic">
                  Başlangıç Tarihi
                </label>
                <input
                  id="kampanya-baslangic"
                  type="date"
                  value={baslangic}
                  onChange={(e) => setBaslangic(e.target.value)}
                  style={inputStili}
                />

                <label htmlFor="kampanya-bitis">
                  Bitiş Tarihi
                </label>
                <input
                  id="kampanya-bitis"
                  type="date"
                  value={bitis}
                  onChange={(e) => setBitis(e.target.value)}
                  style={inputStili}
                />

                <label htmlFor="kampanya-durum">Durum</label>
                <select
                  id="kampanya-durum"
                  value={durum}
                  onChange={(e) =>
                    setDurum(e.target.value as Kampanya['durum'])
                  }
                  style={inputStili}
                >
                  <option value="Aktif">Aktif</option>
                  <option value="Pasif">Pasif</option>
                </select>
              </>
            ) : (
              <>
                <label htmlFor="bildirim-tur">Bildirim Türü</label>
                <select
                  id="bildirim-tur"
                  value={bildirimTuru}
                  onChange={(e) =>
                    setBildirimTuru(e.target.value as Bildirim['tur'])
                  }
                  style={inputStili}
                >
                  <option value="Sipariş">Sipariş</option>
                  <option value="Ödeme">Ödeme</option>
                  <option value="Teslimat">Teslimat</option>
                  <option value="Genel">Genel</option>
                </select>
              </>
            )}

            <div
              style={{
                display: 'flex',
                gap: 10,
                marginTop: 10,
              }}
            >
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

export default KampanyaBildirimYonetimi