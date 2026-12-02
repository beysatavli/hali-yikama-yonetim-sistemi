import { useState } from 'react'

type SiparisDurumu =
  | 'Talep Alındı'
  | 'Randevu Onaylandı'
  | 'Teslim Alındı'
  | 'Fiziksel Kontrol'
  | 'Müşteri Onayı Bekleniyor'
  | 'Yıkamada'
  | 'Kalite Kontrol'
  | 'Teslime Hazır'
  | 'Dağıtımda'
  | 'Teslim Edildi'

type Siparis = {
  id: number
  musteri: string
  telefon: string
  haliAdedi: number
  metrekare: number
  tutar: number
  tarih: string
  durum: SiparisDurumu
  odeme: 'Ödendi' | 'Ödenmedi'
  not: string
}

const durumlar: SiparisDurumu[] = [
  'Talep Alındı',
  'Randevu Onaylandı',
  'Teslim Alındı',
  'Fiziksel Kontrol',
  'Müşteri Onayı Bekleniyor',
  'Yıkamada',
  'Kalite Kontrol',
  'Teslime Hazır',
  'Dağıtımda',
  'Teslim Edildi',
]

const ornekSiparisler: Siparis[] = [
  {
    id: 1001,
    musteri: 'Ayşe Yılmaz',
    telefon: '0500 000 00 01',
    haliAdedi: 2,
    metrekare: 12,
    tutar: 950,
    tarih: '12.10.2026',
    durum: 'Fiziksel Kontrol',
    odeme: 'Ödenmedi',
    not: 'Salon halısında kahve lekesi bulunuyor.',
  },
  {
    id: 1002,
    musteri: 'Mehmet Demir',
    telefon: '0500 000 00 02',
    haliAdedi: 1,
    metrekare: 6,
    tutar: 600,
    tarih: '13.10.2026',
    durum: 'Yıkamada',
    odeme: 'Ödendi',
    not: 'Hassas yıkama talep edildi.',
  },
  {
    id: 1003,
    musteri: 'Zeynep Kaya',
    telefon: '0500 000 00 03',
    haliAdedi: 3,
    metrekare: 18,
    tutar: 1400,
    tarih: '10.10.2026',
    durum: 'Teslime Hazır',
    odeme: 'Ödendi',
    not: '',
  },
]

const paraYaz = (tutar: number) =>
  tutar.toLocaleString('tr-TR', {
    style: 'currency',
    currency: 'TRY',
  })

function SiparisYonetimi() {
  const [siparisler, setSiparisler] =
    useState<Siparis[]>(ornekSiparisler)

  const [arama, setArama] = useState('')
  const [filtre, setFiltre] = useState('Tümü')
  const [seciliSiparisId, setSeciliSiparisId] =
    useState<number | null>(null)

  const seciliSiparis = siparisler.find(
    (siparis) => siparis.id === seciliSiparisId
  )

  const durumGuncelle = (
    id: number,
    yeniDurum: SiparisDurumu
  ) => {
    setSiparisler((onceki) =>
      onceki.map((siparis) =>
        siparis.id === id
          ? { ...siparis, durum: yeniDurum }
          : siparis
      )
    )
  }

  const filtrelenmisSiparisler = siparisler.filter((siparis) => {
    const aranan = arama.toLocaleLowerCase('tr-TR')

    const eslesiyor =
      siparis.musteri.toLocaleLowerCase('tr-TR').includes(aranan) ||
      siparis.id.toString().includes(aranan) ||
      siparis.telefon.includes(aranan)

    return eslesiyor &&
      (filtre === 'Tümü' || siparis.durum === filtre)
  })

  return (
    <section className="content-card">
      <h2>Sipariş Yönetimi</h2>

      <p>
        Firmanıza gelen siparişleri görüntüleyebilir,
        detaylarını inceleyebilir ve süreçlerini takip edebilirsiniz.
      </p>

      <p>
        <strong>Demo:</strong> İşlemler yalnızca örnek verilerde
        yapılmaktadır. Gerçek siparişler backend'den gelecektir.
      </p>

      <div style={{
        display: 'flex',
        gap: 12,
        flexWrap: 'wrap',
        marginBottom: 24,
      }}>
        <input
          type="text"
          placeholder="Müşteri, telefon veya sipariş no ara..."
          value={arama}
          onChange={(e) => setArama(e.target.value)}
          style={{
            padding: 12,
            border: '1px solid #cbd5e1',
            borderRadius: 8,
            flex: 1,
            minWidth: 220,
          }}
        />

        <select
          value={filtre}
          onChange={(e) => setFiltre(e.target.value)}
          style={{
            padding: 12,
            border: '1px solid #cbd5e1',
            borderRadius: 8,
          }}
        >
          <option value="Tümü">Tüm Durumlar</option>
          {durumlar.map((durum) => (
            <option key={durum} value={durum}>
              {durum}
            </option>
          ))}
        </select>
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
                'Sipariş No',
                'Müşteri',
                'Halı Adedi',
                'Metrekare',
                'Tutar',
                'Durum',
                'Ödeme',
                'İşlem',
              ].map((baslik) => (
                <th key={baslik} style={{
                  padding: 12,
                  borderBottom: '1px solid #e2e8f0',
                  whiteSpace: 'nowrap',
                }}>
                  {baslik}
                </th>
              ))}
            </tr>
          </thead>

          <tbody>
            {filtrelenmisSiparisler.map((siparis) => (
              <tr key={siparis.id}>
                <td style={{ padding: 12 }}>#{siparis.id}</td>
                <td style={{ padding: 12 }}>{siparis.musteri}</td>
                <td style={{ padding: 12 }}>{siparis.haliAdedi}</td>
                <td style={{ padding: 12 }}>{siparis.metrekare} m²</td>
                <td style={{ padding: 12 }}>
                  {paraYaz(siparis.tutar)}
                </td>
                <td style={{ padding: 12 }}>{siparis.durum}</td>
                <td style={{ padding: 12 }}>{siparis.odeme}</td>
                <td style={{ padding: 12 }}>
                  <button
                    type="button"
                    onClick={() => setSeciliSiparisId(siparis.id)}
                  >
                    Detay
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {filtrelenmisSiparisler.length === 0 && (
          <p style={{ padding: 24, textAlign: 'center' }}>
            Aramanıza uygun sipariş bulunamadı.
          </p>
        )}
      </div>

      {seciliSiparis && (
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
            aria-label="Sipariş Detayları"
            style={{
              width: '100%',
              maxWidth: 500,
              maxHeight: '85vh',
              overflowY: 'auto',
              background: 'white',
              borderRadius: 14,
              padding: 28,
            }}
          >
            <h2>Sipariş #{seciliSiparis.id}</h2>

            <p><strong>Müşteri:</strong> {seciliSiparis.musteri}</p>
            <p><strong>Telefon:</strong> {seciliSiparis.telefon}</p>
            <p><strong>Halı Adedi:</strong> {seciliSiparis.haliAdedi}</p>
            <p><strong>Metrekare:</strong> {seciliSiparis.metrekare} m²</p>
            <p><strong>Tutar:</strong> {paraYaz(seciliSiparis.tutar)}</p>
            <p><strong>Tarih:</strong> {seciliSiparis.tarih}</p>
            <p><strong>Ödeme:</strong> {seciliSiparis.odeme}</p>
            <p><strong>Not:</strong> {seciliSiparis.not || 'Yok'}</p>

            <label htmlFor="siparis-durum">
              <strong>Sipariş Durumu</strong>
            </label>

            <select
              id="siparis-durum"
              value={seciliSiparis.durum}
              onChange={(e) =>
                durumGuncelle(
                  seciliSiparis.id,
                  e.target.value as SiparisDurumu
                )
              }
              style={{
                display: 'block',
                width: '100%',
                padding: 12,
                marginTop: 8,
                marginBottom: 20,
                borderRadius: 8,
                border: '1px solid #cbd5e1',
              }}
            >
              {durumlar.map((durum) => (
                <option key={durum} value={durum}>
                  {durum}
                </option>
              ))}
            </select>

            <button
              type="button"
              onClick={() => setSeciliSiparisId(null)}
              style={{
                background: '#00897b',
                color: 'white',
                border: 'none',
                borderRadius: 8,
                padding: '10px 20px',
                cursor: 'pointer',
              }}
            >
              Kapat
            </button>
          </div>
        </div>
      )}
    </section>
  )
}

export default SiparisYonetimi