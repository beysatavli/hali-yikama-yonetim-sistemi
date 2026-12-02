import { useState } from 'react'

type PersonelDurumu = 'Aktif' | 'Pasif'

type Personel = {
  id: number
  ad: string
  telefon: string
  gorev: string
  durum: PersonelDurumu
  atananGorevler: string[]
}

const ornekPersoneller: Personel[] = [
  {
    id: 1,
    ad: 'Ahmet Yılmaz',
    telefon: '0500 000 00 01',
    gorev: 'Yıkama Personeli',
    durum: 'Aktif',
    atananGorevler: [
      'Sipariş #1002 - Halı yıkama',
      'Sipariş #1003 - Kalite kontrol',
    ],
  },
  {
    id: 2,
    ad: 'Mehmet Demir',
    telefon: '0500 000 00 02',
    gorev: 'Kurye',
    durum: 'Aktif',
    atananGorevler: [
      'Sipariş #1001 - Halı alımı',
    ],
  },
  {
    id: 3,
    ad: 'Ayşe Kaya',
    telefon: '0500 000 00 03',
    gorev: 'Kalite Kontrol',
    durum: 'Pasif',
    atananGorevler: [],
  },
]

const gorevTurleri = [
  'Yıkama Personeli',
  'Kurye',
  'Kalite Kontrol',
  'Operasyon Sorumlusu',
  'Firma Yöneticisi',
]

function PersonelYonetimi() {
  const [personeller, setPersoneller] =
    useState<Personel[]>(ornekPersoneller)

  const [arama, setArama] = useState('')
  const [durumFiltresi, setDurumFiltresi] = useState('Tümü')
  const [formAcik, setFormAcik] = useState(false)
  const [duzenlenenId, setDuzenlenenId] =
    useState<number | null>(null)
  const [seciliPersonelId, setSeciliPersonelId] =
    useState<number | null>(null)

  const [ad, setAd] = useState('')
  const [telefon, setTelefon] = useState('')
  const [gorev, setGorev] = useState(gorevTurleri[0])
  const [hata, setHata] = useState('')

  const seciliPersonel = personeller.find(
    (p) => p.id === seciliPersonelId
  )

  const filtrelenmis = personeller.filter((p) => {
    const aranan = arama.toLocaleLowerCase('tr-TR')

    const aramaUyuyor =
      p.ad.toLocaleLowerCase('tr-TR').includes(aranan) ||
      p.telefon.includes(aranan) ||
      p.gorev.toLocaleLowerCase('tr-TR').includes(aranan)

    const durumUyuyor =
      durumFiltresi === 'Tümü' ||
      p.durum === durumFiltresi

    return aramaUyuyor && durumUyuyor
  })

  const formKapat = () => {
    setFormAcik(false)
    setDuzenlenenId(null)
    setHata('')
  }

  const yeniPersonel = () => {
    setAd('')
    setTelefon('')
    setGorev(gorevTurleri[0])
    setDuzenlenenId(null)
    setHata('')
    setFormAcik(true)
  }

  const duzenle = (personel: Personel) => {
    setAd(personel.ad)
    setTelefon(personel.telefon)
    setGorev(personel.gorev)
    setDuzenlenenId(personel.id)
    setHata('')
    setFormAcik(true)
  }

  const kaydet = () => {
    if (!ad.trim() || !telefon.trim()) {
      setHata('Lütfen ad ve telefon bilgilerini doldurun.')
      return
    }

    setPersoneller((onceki) => {
      if (duzenlenenId !== null) {
        return onceki.map((p) =>
          p.id === duzenlenenId
            ? {
                ...p,
                ad: ad.trim(),
                telefon: telefon.trim(),
                gorev,
              }
            : p
        )
      }

      const yeniPersonel: Personel = {
        id: Math.max(0, ...onceki.map((p) => p.id)) + 1,
        ad: ad.trim(),
        telefon: telefon.trim(),
        gorev,
        durum: 'Aktif',
        atananGorevler: [],
      }

      return [...onceki, yeniPersonel]
    })

    formKapat()
  }

  const durumDegistir = (id: number) => {
    setPersoneller((onceki) =>
      onceki.map((p) =>
        p.id === id
          ? {
              ...p,
              durum: p.durum === 'Aktif'
                ? 'Pasif'
                : 'Aktif',
            }
          : p
      )
    )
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
      <h2>Personel Yönetimi</h2>

      <p>
        Firmanızın çalışanlarını, görevlerini ve
        çalışma durumlarını yönetin.
      </p>

      <p>
        <strong>Demo:</strong> Personel bilgileri örnektir.
        Değişiklikler henüz backend'e kaydedilmiyor.
      </p>

      <div style={{
        display: 'flex',
        gap: 12,
        flexWrap: 'wrap',
        marginBottom: 24,
      }}>
        <input
          type="text"
          placeholder="Personel adı, telefon veya görev ara..."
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

        <select
          value={durumFiltresi}
          onChange={(e) => setDurumFiltresi(e.target.value)}
          style={{
            ...inputStili,
            width: 'auto',
            margin: 0,
          }}
        >
          <option value="Tümü">Tüm Personeller</option>
          <option value="Aktif">Aktif</option>
          <option value="Pasif">Pasif</option>
        </select>

        <button type="button" onClick={yeniPersonel}>
          + Yeni Personel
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
              {[
                'Personel',
                'Telefon',
                'Görev',
                'Durum',
                'Atanan Görev',
                'İşlemler',
              ].map((baslik) => (
                <th
                  key={baslik}
                  style={{
                    padding: 12,
                    borderBottom: '1px solid #e2e8f0',
                    whiteSpace: 'nowrap',
                  }}
                >
                  {baslik}
                </th>
              ))}
            </tr>
          </thead>

          <tbody>
            {filtrelenmis.map((p) => (
              <tr key={p.id}>
                <td style={{ padding: 12 }}>{p.ad}</td>
                <td style={{ padding: 12 }}>{p.telefon}</td>
                <td style={{ padding: 12 }}>{p.gorev}</td>
                <td style={{ padding: 12 }}>
                  <span style={{
                    color: p.durum === 'Aktif'
                      ? '#166534'
                      : '#991b1b',
                    fontWeight: 600,
                  }}>
                    {p.durum}
                  </span>
                </td>
                <td style={{ padding: 12 }}>
                  {p.atananGorevler.length}
                </td>
                <td style={{ padding: 12 }}>
                  <div style={{
                    display: 'flex',
                    gap: 8,
                    flexWrap: 'wrap',
                  }}>
                    <button
                      type="button"
                      onClick={() => setSeciliPersonelId(p.id)}
                    >
                      Detay
                    </button>

                    <button
                      type="button"
                      onClick={() => duzenle(p)}
                    >
                      Düzenle
                    </button>

                    <button
                      type="button"
                      onClick={() => durumDegistir(p.id)}
                    >
                      {p.durum === 'Aktif'
                        ? 'Pasifleştir'
                        : 'Aktifleştir'}
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {filtrelenmis.length === 0 && (
          <p style={{ padding: 24, textAlign: 'center' }}>
            Personel bulunamadı.
          </p>
        )}
      </div>

      {seciliPersonel && (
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
            aria-label="Personel Detayları"
            style={{
              background: 'white',
              padding: 28,
              borderRadius: 14,
              width: '100%',
              maxWidth: 450,
            }}
          >
            <h2>Personel Detayları</h2>

            <p><strong>Ad:</strong> {seciliPersonel.ad}</p>
            <p><strong>Telefon:</strong> {seciliPersonel.telefon}</p>
            <p><strong>Görev:</strong> {seciliPersonel.gorev}</p>
            <p><strong>Durum:</strong> {seciliPersonel.durum}</p>

            <h3>Atanan Görevler</h3>

            {seciliPersonel.atananGorevler.length > 0 ? (
              <ul>
                {seciliPersonel.atananGorevler.map(
                  (gorev, index) => (
                    <li key={index}>{gorev}</li>
                  )
                )}
              </ul>
            ) : (
              <p>Atanmış görev bulunmuyor.</p>
            )}

            <button
              type="button"
              onClick={() => setSeciliPersonelId(null)}
            >
              Kapat
            </button>
          </div>
        </div>
      )}

      {formAcik && (
        <div style={{
          position: 'fixed',
          inset: 0,
          background: 'rgba(15,23,42,0.55)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          padding: 20,
          zIndex: 1000,
        }}>
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Personel Formu"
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
                ? 'Yeni Personel Ekle'
                : 'Personel Düzenle'}
            </h2>

            <label htmlFor="personel-ad">Ad Soyad</label>
            <input
              id="personel-ad"
              value={ad}
              onChange={(e) => setAd(e.target.value)}
              style={inputStili}
            />

            <label htmlFor="personel-telefon">Telefon</label>
            <input
              id="personel-telefon"
              value={telefon}
              onChange={(e) => setTelefon(e.target.value)}
              style={inputStili}
            />

            <label htmlFor="personel-gorev">Görev</label>
            <select
              id="personel-gorev"
              value={gorev}
              onChange={(e) => setGorev(e.target.value)}
              style={inputStili}
            >
              {gorevTurleri.map((tur) => (
                <option key={tur} value={tur}>
                  {tur}
                </option>
              ))}
            </select>

            {hata && (
              <p role="alert" style={{ color: '#b91c1c' }}>
                {hata}
              </p>
            )}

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

export default PersonelYonetimi