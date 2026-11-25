import { useState } from 'react'

type Odeme = {
  id: number
  siparisNo: number
  musteri: string
  firma: string
  tutar: number
  komisyonOrani: number
  durum: 'Ödendi' | 'Ödenmedi' | 'İade Edildi'
  tarih: string
}

const ornekOdemeler: Odeme[] = [
  {
    id: 1,
    siparisNo: 1001,
    musteri: 'Ayşe Yılmaz',
    firma: 'Örnek Halı Yıkama',
    tutar: 950,
    komisyonOrani: 10,
    durum: 'Ödenmedi',
    tarih: '12.10.2026',
  },
  {
    id: 2,
    siparisNo: 1002,
    musteri: 'Mehmet Demir',
    firma: 'Demo Temizlik',
    tutar: 600,
    komisyonOrani: 10,
    durum: 'Ödendi',
    tarih: '13.10.2026',
  },
  {
    id: 3,
    siparisNo: 1003,
    musteri: 'Zeynep Kaya',
    firma: 'Örnek Halı Yıkama',
    tutar: 1400,
    komisyonOrani: 10,
    durum: 'Ödendi',
    tarih: '10.10.2026',
  },
]

const paraYaz = (tutar: number) =>
  tutar.toLocaleString('tr-TR', {
    style: 'currency',
    currency: 'TRY',
  })

function OdemeYonetimi() {
  const [arama, setArama] = useState('')
  const [durumFiltresi, setDurumFiltresi] = useState('Tümü')
  const [seciliOdeme, setSeciliOdeme] = useState<Odeme | null>(null)

  const toplamIslemHacmi = ornekOdemeler.reduce(
    (toplam, odeme) => toplam + odeme.tutar,
    0
  )

  const odenenler = ornekOdemeler.filter(
    (odeme) => odeme.durum === 'Ödendi'
  )

  const toplamTahsilat = odenenler.reduce(
    (toplam, odeme) => toplam + odeme.tutar,
    0
  )

  const toplamKomisyon = odenenler.reduce(
    (toplam, odeme) =>
      toplam + (odeme.tutar * odeme.komisyonOrani) / 100,
    0
  )

  const firmaHakedisleri = toplamTahsilat - toplamKomisyon

  const filtrelenmisOdemeler = ornekOdemeler.filter((odeme) => {
    const aranan = arama.toLocaleLowerCase('tr-TR')

    const aramaUyuyor =
      odeme.musteri.toLocaleLowerCase('tr-TR').includes(aranan) ||
      odeme.firma.toLocaleLowerCase('tr-TR').includes(aranan) ||
      odeme.siparisNo.toString().includes(aranan)

    const durumUyuyor =
      durumFiltresi === 'Tümü' ||
      odeme.durum === durumFiltresi

    return aramaUyuyor && durumUyuyor
  })

  return (
    <>
      <section className="content-card">
        <h2>Ödemeler ve Komisyonlar</h2>
        <p>
          Platformun ödeme işlemlerini, komisyonlarını ve
          firma hakedişlerini takip edebilirsiniz.
        </p>
        <p>
          <strong>Demo:</strong> Bütün tutarlar örnek verilerle
          hesaplanmaktadır. Gerçek ödeme yapılmaz.
        </p>
      </section>

      <div className="stats-grid" style={{ marginTop: 24 }}>
        <div className="stat-card">
          <h3>Toplam İşlem Hacmi</h3>
          <p>{paraYaz(toplamIslemHacmi)}</p>
        </div>

        <div className="stat-card">
          <h3>Toplam Tahsilat</h3>
          <p>{paraYaz(toplamTahsilat)}</p>
        </div>

        <div className="stat-card">
          <h3>Platform Komisyonu</h3>
          <p>{paraYaz(toplamKomisyon)}</p>
        </div>

        <div className="stat-card">
          <h3>Firma Hakedişleri</h3>
          <p>{paraYaz(firmaHakedisleri)}</p>
        </div>
      </div>

      <section className="content-card">
        <h2>Ödeme Geçmişi</h2>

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
            placeholder="Müşteri, firma veya sipariş no ara..."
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

          <select
            value={durumFiltresi}
            onChange={(e) => setDurumFiltresi(e.target.value)}
            style={{
              padding: 12,
              border: '1px solid #cbd5e1',
              borderRadius: 8,
            }}
          >
            <option value="Tümü">Tüm Ödemeler</option>
            <option value="Ödendi">Ödendi</option>
            <option value="Ödenmedi">Ödenmedi</option>
            <option value="İade Edildi">İade Edildi</option>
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
                  'Tutar',
                  'Durum',
                  'Tarih',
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
              {filtrelenmisOdemeler.map((odeme) => (
                <tr key={odeme.id}>
                  <td style={{ padding: 12 }}>
                    #{odeme.siparisNo}
                  </td>
                  <td style={{ padding: 12 }}>{odeme.musteri}</td>
                  <td style={{ padding: 12 }}>{odeme.firma}</td>
                  <td style={{ padding: 12 }}>
                    {paraYaz(odeme.tutar)}
                  </td>
                  <td style={{ padding: 12 }}>
                    <span
                      style={{
                        color:
                          odeme.durum === 'Ödendi'
                            ? '#166534'
                            : odeme.durum === 'İade Edildi'
                              ? '#991b1b'
                              : '#92400e',
                        fontWeight: 600,
                      }}
                    >
                      {odeme.durum}
                    </span>
                  </td>
                  <td style={{ padding: 12 }}>{odeme.tarih}</td>
                  <td style={{ padding: 12 }}>
                    <button
                      type="button"
                      onClick={() => setSeciliOdeme(odeme)}
                    >
                      Detay
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {filtrelenmisOdemeler.length === 0 && (
            <p style={{ padding: 24, textAlign: 'center' }}>
              Aramanıza uygun ödeme bulunamadı.
            </p>
          )}
        </div>
      </section>

      {seciliOdeme && (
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
            aria-label="Ödeme Detayları"
            style={{
              width: '100%',
              maxWidth: 470,
              background: 'white',
              borderRadius: 15,
              padding: 28,
            }}
          >
            <h2>Ödeme Detayları</h2>

            <p><strong>Sipariş:</strong> #{seciliOdeme.siparisNo}</p>
            <p><strong>Müşteri:</strong> {seciliOdeme.musteri}</p>
            <p><strong>Firma:</strong> {seciliOdeme.firma}</p>
            <p><strong>Tarih:</strong> {seciliOdeme.tarih}</p>
            <p><strong>Durum:</strong> {seciliOdeme.durum}</p>
            <p><strong>Tutar:</strong> {paraYaz(seciliOdeme.tutar)}</p>
            <p>
              <strong>Komisyon Oranı:</strong>{' '}
              %{seciliOdeme.komisyonOrani}
            </p>
            <p>
              <strong>Komisyon:</strong>{' '}
              {paraYaz(
                seciliOdeme.tutar *
                  seciliOdeme.komisyonOrani / 100
              )}
            </p>
            <p>
              <strong>Firma Payı:</strong>{' '}
              {paraYaz(
                seciliOdeme.tutar *
                  (1 - seciliOdeme.komisyonOrani / 100)
              )}
            </p>

            <p style={{ fontSize: 13 }}>
              Bu hesaplar demo amaçlıdır. Gerçek hakediş
              ve ödeme durumu backend üzerinden doğrulanacaktır.
            </p>

            <button
              type="button"
              onClick={() => setSeciliOdeme(null)}
              style={{
                background: '#2563eb',
                color: 'white',
                border: 'none',
                borderRadius: 8,
                padding: '10px 20px',
                cursor: 'pointer',
                marginTop: 12,
              }}
            >
              Kapat
            </button>
          </div>
        </div>
      )}
    </>
  )
}

export default OdemeYonetimi