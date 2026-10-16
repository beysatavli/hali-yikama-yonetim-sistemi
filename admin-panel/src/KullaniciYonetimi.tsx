import { useState } from 'react'

type Kullanici = {
  id: number
  ad: string
  email: string
  telefon: string
  rol: 'Müşteri' | 'Firma Sahibi'
  durum: 'Aktif' | 'Pasif'
  siparisSayisi: number
}

const ornekKullanicilar: Kullanici[] = [
  {
    id: 1,
    ad: 'Ayşe Yılmaz',
    email: 'ayse@example.com',
    telefon: '0500 000 00 01',
    rol: 'Müşteri',
    durum: 'Aktif',
    siparisSayisi: 3,
  },
  {
    id: 2,
    ad: 'Mehmet Demir',
    email: 'mehmet@example.com',
    telefon: '0500 000 00 02',
    rol: 'Firma Sahibi',
    durum: 'Aktif',
    siparisSayisi: 0,
  },
  {
    id: 3,
    ad: 'Zeynep Kaya',
    email: 'zeynep@example.com',
    telefon: '0500 000 00 03',
    rol: 'Müşteri',
    durum: 'Pasif',
    siparisSayisi: 1,
  },
]

function KullaniciYonetimi() {
  const [kullanicilar, setKullanicilar] =
    useState<Kullanici[]>(ornekKullanicilar)

  const [arama, setArama] = useState('')
  const [rolFiltresi, setRolFiltresi] = useState('Tümü')
  const [seciliKullanici, setSeciliKullanici] =
    useState<Kullanici | null>(null)

  const durumDegistir = (id: number) => {
    setKullanicilar((onceki) =>
      onceki.map((kullanici) =>
        kullanici.id === id
          ? {
              ...kullanici,
              durum: kullanici.durum === 'Aktif'
                ? 'Pasif' as const
                : 'Aktif' as const,
            }
          : kullanici
      )
    )

    setSeciliKullanici(null)
  }

  const filtrelenmisKullanicilar = kullanicilar.filter(
    (kullanici) => {
      const aranan = arama.toLocaleLowerCase('tr-TR')

      const aramaUyuyor =
        kullanici.ad.toLocaleLowerCase('tr-TR').includes(aranan) ||
        kullanici.email.toLocaleLowerCase('tr-TR').includes(aranan)

      const rolUyuyor =
        rolFiltresi === 'Tümü' || kullanici.rol === rolFiltresi

      return aramaUyuyor && rolUyuyor
    }
  )

  return (
    <section className="content-card">
      <h2>Kullanıcı Yönetimi</h2>

      <p>
        Kullanıcı hesaplarını görüntüleyebilir, arayabilir
        ve hesap durumlarını yönetebilirsiniz.
      </p>

      <p>
        <strong>Demo:</strong> Veriler örnektir ve
        backend'e kaydedilmiyor.
      </p>

      <div
        style={{
          display: 'flex',
          gap: 15,
          marginBottom: 25,
          flexWrap: 'wrap',
        }}
      >
        <input
          type="text"
          placeholder="İsim veya e-posta ara..."
          value={arama}
          onChange={(e) => setArama(e.target.value)}
          style={{
            padding: 12,
            border: '1px solid #cbd5e1',
            borderRadius: 8,
            flex: 1,
            minWidth: 200,
          }}
        />

        <select
          value={rolFiltresi}
          onChange={(e) => setRolFiltresi(e.target.value)}
          style={{
            padding: 12,
            border: '1px solid #cbd5e1',
            borderRadius: 8,
          }}
        >
          <option value="Tümü">Tüm Kullanıcılar</option>
          <option value="Müşteri">Müşteriler</option>
          <option value="Firma Sahibi">Firma Sahipleri</option>
        </select>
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
              {[
                'Ad Soyad',
                'E-posta',
                'Rol',
                'Durum',
                'Sipariş',
                'İşlemler',
              ].map((baslik) => (
                <th
                  key={baslik}
                  style={{
                    padding: 12,
                    borderBottom: '1px solid #e2e8f0',
                  }}
                >
                  {baslik}
                </th>
              ))}
            </tr>
          </thead>

          <tbody>
            {filtrelenmisKullanicilar.map((kullanici) => (
              <tr key={kullanici.id}>
                <td style={{ padding: 12 }}>{kullanici.ad}</td>
                <td style={{ padding: 12 }}>{kullanici.email}</td>
                <td style={{ padding: 12 }}>{kullanici.rol}</td>

                <td style={{ padding: 12 }}>
                  <span
                    style={{
                      color: kullanici.durum === 'Aktif'
                        ? '#166534'
                        : '#991b1b',
                      fontWeight: 600,
                    }}
                  >
                    {kullanici.durum}
                  </span>
                </td>

                <td style={{ padding: 12 }}>
                  {kullanici.siparisSayisi}
                </td>

                <td style={{ padding: 12 }}>
                  <button
                    onClick={() => setSeciliKullanici(kullanici)}
                  >
                    Detay
                  </button>
                  {' '}
                  <button
                    onClick={() => durumDegistir(kullanici.id)}
                  >
                    {kullanici.durum === 'Aktif'
                      ? 'Pasifleştir'
                      : 'Aktifleştir'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {filtrelenmisKullanicilar.length === 0 && (
          <p style={{ padding: 20, textAlign: 'center' }}>
            Kullanıcı bulunamadı.
          </p>
        )}
      </div>

      {seciliKullanici && (
        <div
          onClick={() => setSeciliKullanici(null)}
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(15,23,42,0.5)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            zIndex: 1000,
            padding: 20,
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Kullanıcı Detayları"
            onClick={(e) => e.stopPropagation()}
            style={{
              background: 'white',
              padding: 30,
              borderRadius: 15,
              width: '100%',
              maxWidth: 450,
            }}
          >
            <h2>Kullanıcı Detayları</h2>

            <p><strong>Ad Soyad:</strong> {seciliKullanici.ad}</p>
            <p><strong>E-posta:</strong> {seciliKullanici.email}</p>
            <p><strong>Telefon:</strong> {seciliKullanici.telefon}</p>
            <p><strong>Rol:</strong> {seciliKullanici.rol}</p>
            <p><strong>Durum:</strong> {seciliKullanici.durum}</p>
            <p>
              <strong>Sipariş Sayısı:</strong>{' '}
              {seciliKullanici.siparisSayisi}
            </p>

            <p>
              Sipariş geçmişi, backend bağlantısından sonra
              burada görüntülenecek.
            </p>

            <button onClick={() => setSeciliKullanici(null)}>
              Kapat
            </button>
          </div>
        </div>
      )}
    </section>
  )
}

export default KullaniciYonetimi