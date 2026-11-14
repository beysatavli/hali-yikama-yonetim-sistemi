import { useState } from 'react'

type Siparis = {
  id: number
  musteri: string
  firma: string
  haliAdedi: number
  tutar: number
  durum: string
  odeme: 'Ödendi' | 'Ödenmedi'
  tarih: string
  gecmis: string[]
}

const ornekSiparisler: Siparis[] = [
  {
    id: 1001,
    musteri: 'Ayşe Yılmaz',
    firma: 'Örnek Halı Yıkama',
    haliAdedi: 2,
    tutar: 950,
    durum: 'Fiziksel Kontrol Yapıldı',
    odeme: 'Ödenmedi',
    tarih: '12.10.2026',
    gecmis: [
      'Talep Oluşturuldu',
      'Firma Seçildi',
      'Randevu Oluşturuldu',
      'Halılar Teslim Alındı',
      'Firma Tesisine Ulaştı',
      'Fiziksel Kontrol Yapıldı',
    ],
  },
  {
    id: 1002,
    musteri: 'Mehmet Demir',
    firma: 'Demo Temizlik',
    haliAdedi: 1,
    tutar: 600,
    durum: 'Yıkamaya Alındı',
    odeme: 'Ödendi',
    tarih: '13.10.2026',
    gecmis: [
      'Talep Oluşturuldu',
      'Firma Seçildi',
      'Randevu Onaylandı',
      'Halılar Teslim Alındı',
      'Fiziksel Kontrol Yapıldı',
      'Müşteri Onayı',
      'Ödeme Alındı',
      'Yıkamaya Alındı',
    ],
  },
  {
    id: 1003,
    musteri: 'Zeynep Kaya',
    firma: 'Örnek Halı Yıkama',
    haliAdedi: 3,
    tutar: 1400,
    durum: 'Teslim Edildi',
    odeme: 'Ödendi',
    tarih: '10.10.2026',
    gecmis: [
      'Talep Oluşturuldu',
      'Randevu Onaylandı',
      'Halılar Teslim Alındı',
      'Müşteri Onayı',
      'Ödeme Alındı',
      'Yıkamaya Alındı',
      'Kalite Kontrol',
      'Teslime Hazır',
      'Dağıtımda',
      'Teslim Edildi',
    ],
  },
]

function SiparisYonetimi() {
  const [arama, setArama] = useState('')
  const [durumFiltresi, setDurumFiltresi] = useState('Tümü')
  const [seciliSiparis, setSeciliSiparis] = useState<Siparis | null>(null)

  const durumlar = [...new Set(ornekSiparisler.map((s) => s.durum))]

  const filtrelenmisSiparisler = ornekSiparisler.filter((siparis) => {
    const aranan = arama.toLocaleLowerCase('tr-TR')

    const aramaUyuyor =
      siparis.musteri.toLocaleLowerCase('tr-TR').includes(aranan) ||
      siparis.firma.toLocaleLowerCase('tr-TR').includes(aranan) ||
      siparis.id.toString().includes(aranan)

    return (
      aramaUyuyor &&
      (durumFiltresi === 'Tümü' || siparis.durum === durumFiltresi)
    )
  })

  return (
    <section className="content-card">
      <h2>Tüm Siparişler</h2>
      <p>
        Platformdaki firmaların siparişlerini ve işlem geçmişlerini
        görüntüleyebilirsiniz.
      </p>
      <p>
        <strong>Demo:</strong> Sipariş verileri örnektir.
        Henüz backend bağlantısı yapılmadı.
      </p>

      <div
        style={{
          display: 'flex',
          gap: 12,
          flexWrap: 'wrap',
          marginBottom: 24,
        }}
      >
        <input
          type="text"
          placeholder="Müşteri, firma veya sipariş numarası ara..."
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
          value={durumFiltresi}
          onChange={(e) => setDurumFiltresi(e.target.value)}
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
                'Sipariş No',
                'Müşteri',
                'Firma',
                'Halı Adedi',
                'Tutar',
                'Durum',
                'Ödeme',
                'İşlem',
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
            {filtrelenmisSiparisler.map((siparis) => (
              <tr key={siparis.id}>
                <td style={{ padding: 12 }}>#{siparis.id}</td>
                <td style={{ padding: 12 }}>{siparis.musteri}</td>
                <td style={{ padding: 12 }}>{siparis.firma}</td>
                <td style={{ padding: 12 }}>{siparis.haliAdedi}</td>
                <td style={{ padding: 12 }}>
                  {siparis.tutar.toLocaleString('tr-TR')} ₺
                </td>
                <td style={{ padding: 12 }}>{siparis.durum}</td>
                <td style={{ padding: 12 }}>
                  <span
                    style={{
                      color:
                        siparis.odeme === 'Ödendi'
                          ? '#166534'
                          : '#92400e',
                      fontWeight: 600,
                    }}
                  >
                    {siparis.odeme}
                  </span>
                </td>
                <td style={{ padding: 12 }}>
                  <button
                    type="button"
                    onClick={() => setSeciliSiparis(siparis)}
                    style={{ cursor: 'pointer' }}
                  >
                    Detay
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {filtrelenmisSiparisler.length === 0 && (
          <p style={{ padding: 25, textAlign: 'center' }}>
            Aramanıza uygun sipariş bulunamadı.
          </p>
        )}
      </div>

      {seciliSiparis && (
        <div
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(15, 23, 42, 0.55)',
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
            aria-label="Sipariş Detayları"
            style={{
              background: 'white',
              borderRadius: 15,
              padding: 25,
              width: '100%',
              maxWidth: 520,
              maxHeight: '85vh',
              overflowY: 'auto',
            }}
          >
            <h2>Sipariş #{seciliSiparis.id}</h2>

            <p><strong>Müşteri:</strong> {seciliSiparis.musteri}</p>
            <p><strong>Firma:</strong> {seciliSiparis.firma}</p>
            <p><strong>Tarih:</strong> {seciliSiparis.tarih}</p>
            <p><strong>Halı Adedi:</strong> {seciliSiparis.haliAdedi}</p>
            <p><strong>Tutar:</strong> {seciliSiparis.tutar} ₺</p>
            <p><strong>Durum:</strong> {seciliSiparis.durum}</p>
            <p><strong>Ödeme:</strong> {seciliSiparis.odeme}</p>

            <h3>İşlem Geçmişi</h3>

            <ol style={{ paddingLeft: 24, lineHeight: 2 }}>
              {seciliSiparis.gecmis.map((islem, index) => (
                <li key={index}>{islem}</li>
              ))}
            </ol>

            <button
              type="button"
              onClick={() => setSeciliSiparis(null)}
              style={{
                background: '#2563eb',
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