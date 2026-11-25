import { useState } from 'react'

type OdemeDurumu = 'Ödendi' | 'Bekliyor' | 'İade Edildi'
type OdemeYontemi = 'Kredi Kartı' | 'Havale/EFT' | 'Nakit'

type Odeme = {
  id: number
  siparisNo: number
  musteri: string
  tutar: number
  komisyonOrani: number
  yontem: OdemeYontemi
  durum: OdemeDurumu
  tarih: string
}

const ornekOdemeler: Odeme[] = [
  {
    id: 1,
    siparisNo: 1001,
    musteri: 'Ayşe Yılmaz',
    tutar: 1200,
    komisyonOrani: 10,
    yontem: 'Kredi Kartı',
    durum: 'Bekliyor',
    tarih: '2026-10-16',
  },
  {
    id: 2,
    siparisNo: 1002,
    musteri: 'Mehmet Demir',
    tutar: 950,
    komisyonOrani: 10,
    yontem: 'Kredi Kartı',
    durum: 'Ödendi',
    tarih: '2026-10-15',
  },
  {
    id: 3,
    siparisNo: 1003,
    musteri: 'Zeynep Kaya',
    tutar: 1800,
    komisyonOrani: 10,
    yontem: 'Havale/EFT',
    durum: 'Ödendi',
    tarih: '2026-10-14',
  },
  {
    id: 4,
    siparisNo: 1004,
    musteri: 'Ali Çelik',
    tutar: 700,
    komisyonOrani: 10,
    yontem: 'Nakit',
    durum: 'İade Edildi',
    tarih: '2026-10-13',
  },
]

const para = (tutar: number) =>
  new Intl.NumberFormat('tr-TR', {
    style: 'currency',
    currency: 'TRY',
  }).format(tutar)

function OdemeYonetimi() {
  const [odemeler] = useState<Odeme[]>(ornekOdemeler)
  const [arama, setArama] = useState('')
  const [durumFiltresi, setDurumFiltresi] = useState('Tümü')
  const [seciliOdemeId, setSeciliOdemeId] =
    useState<number | null>(null)

  const seciliOdeme = odemeler.find(
    (odeme) => odeme.id === seciliOdemeId
  )

  const odenenler = odemeler.filter(
    (odeme) => odeme.durum === 'Ödendi'
  )

  const bekleyenler = odemeler.filter(
    (odeme) => odeme.durum === 'Bekliyor'
  )

  const iadeler = odemeler.filter(
    (odeme) => odeme.durum === 'İade Edildi'
  )

  const toplamTahsilat = odenenler.reduce(
    (toplam, odeme) => toplam + odeme.tutar,
    0
  )

  const bekleyenTutar = bekleyenler.reduce(
    (toplam, odeme) => toplam + odeme.tutar,
    0
  )

  const toplamKomisyon = odenenler.reduce(
    (toplam, odeme) =>
      toplam + (odeme.tutar * odeme.komisyonOrani) / 100,
    0
  )

  const netKazanc = toplamTahsilat - toplamKomisyon

  const toplamIade = iadeler.reduce(
    (toplam, odeme) => toplam + odeme.tutar,
    0
  )

  const filtrelenmisOdemeler = odemeler.filter((odeme) => {
    const aranan = arama.toLocaleLowerCase('tr-TR')

    const aramaUyuyor =
      odeme.musteri
        .toLocaleLowerCase('tr-TR')
        .includes(aranan) ||
      String(odeme.siparisNo).includes(aranan)

    const durumUyuyor =
      durumFiltresi === 'Tümü' ||
      odeme.durum === durumFiltresi

    return aramaUyuyor && durumUyuyor
  })

  const kartlar = [
    {
      baslik: 'Toplam Tahsilat',
      deger: para(toplamTahsilat),
      renk: '#0f766e',
    },
    {
      baslik: 'Bekleyen Ödemeler',
      deger: para(bekleyenTutar),
      renk: '#b45309',
    },
    {
      baslik: 'Platform Komisyonu',
      deger: para(toplamKomisyon),
      renk: '#475569',
    },
    {
      baslik: 'Net Kazanç',
      deger: para(netKazanc),
      renk: '#166534',
    },
  ]

  const hucreStili = {
    padding: 12,
    borderBottom: '1px solid #e2e8f0',
    textAlign: 'left' as const,
    whiteSpace: 'nowrap' as const,
  }

  return (
    <section className="content-card">
      <h2>Ödeme Yönetimi</h2>

      <p>
        Firmanızın tahsilatlarını, bekleyen ödemelerini
        ve platform komisyonlarını takip edin.
      </p>

      <p>
        <strong>Demo:</strong> Aşağıdaki ödemeler örnek
        verilerdir. Gerçek ödeme işlemleri yapılmaz ve
        bilgiler henüz backend'den alınmaz.
      </p>

      <div
        style={{
          display: 'grid',
          gridTemplateColumns:
            'repeat(auto-fit, minmax(180px, 1fr))',
          gap: 16,
          marginTop: 24,
          marginBottom: 24,
        }}
      >
        {kartlar.map((kart) => (
          <div
            key={kart.baslik}
            style={{
              border: '1px solid #e2e8f0',
              borderRadius: 12,
              padding: 20,
              background: '#f8fafc',
            }}
          >
            <p
              style={{
                color: '#64748b',
                margin: '0 0 10px',
              }}
            >
              {kart.baslik}
            </p>

            <h2
              style={{
                color: kart.renk,
                margin: 0,
              }}
            >
              {kart.deger}
            </h2>
          </div>
        ))}
      </div>

      <div
        style={{
          display: 'flex',
          gap: 12,
          flexWrap: 'wrap',
          marginBottom: 22,
        }}
      >
        <input
          type="text"
          placeholder="Müşteri veya sipariş numarası ara..."
          aria-label="Ödeme ara"
          value={arama}
          onChange={(e) => setArama(e.target.value)}
          style={{
            flex: 1,
            minWidth: 210,
            padding: 11,
            border: '1px solid #cbd5e1',
            borderRadius: 8,
          }}
        />

        <select
          aria-label="Ödeme durumu filtresi"
          value={durumFiltresi}
          onChange={(e) => setDurumFiltresi(e.target.value)}
          style={{
            padding: 11,
            border: '1px solid #cbd5e1',
            borderRadius: 8,
          }}
        >
          <option value="Tümü">Tüm Ödemeler</option>
          <option value="Ödendi">Ödendi</option>
          <option value="Bekliyor">Bekliyor</option>
          <option value="İade Edildi">İade Edildi</option>
        </select>
      </div>

      <div style={{ overflowX: 'auto' }}>
        <table
          style={{
            width: '100%',
            borderCollapse: 'collapse',
          }}
        >
          <thead>
            <tr>
              {[
                'Sipariş',
                'Müşteri',
                'Tutar',
                'Komisyon',
                'Ödeme Yöntemi',
                'Durum',
                'Tarih',
                'İşlem',
              ].map((baslik) => (
                <th key={baslik} style={hucreStili}>
                  {baslik}
                </th>
              ))}
            </tr>
          </thead>

          <tbody>
            {filtrelenmisOdemeler.map((odeme) => (
              <tr key={odeme.id}>
                <td style={hucreStili}>
                  #{odeme.siparisNo}
                </td>

                <td style={hucreStili}>
                  {odeme.musteri}
                </td>

                <td style={hucreStili}>
                  {para(odeme.tutar)}
                </td>

                <td style={hucreStili}>
                  %{odeme.komisyonOrani}
                </td>

                <td style={hucreStili}>
                  {odeme.yontem}
                </td>

                <td style={hucreStili}>
                  <span
                    style={{
                      fontWeight: 600,
                      color:
                        odeme.durum === 'Ödendi'
                          ? '#166534'
                          : odeme.durum === 'Bekliyor'
                            ? '#b45309'
                            : '#b91c1c',
                    }}
                  >
                    {odeme.durum}
                  </span>
                </td>

                <td style={hucreStili}>
                  {odeme.tarih}
                </td>

                <td style={hucreStili}>
                  <button
                    type="button"
                    onClick={() =>
                      setSeciliOdemeId(odeme.id)
                    }
                  >
                    Detay
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {filtrelenmisOdemeler.length === 0 && (
          <p
            style={{
              padding: 24,
              textAlign: 'center',
            }}
          >
            Ödeme kaydı bulunamadı.
          </p>
        )}
      </div>

      <p
        style={{
          marginTop: 24,
          color: '#475569',
        }}
      >
        <strong>İade edilen ödeme toplamı:</strong>{' '}
        {para(toplamIade)}
      </p>

      {seciliOdeme && (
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
            aria-label="Ödeme Detayları"
            style={{
              background: 'white',
              borderRadius: 14,
              padding: 28,
              width: '100%',
              maxWidth: 450,
            }}
          >
            <h2>Ödeme Detayları</h2>

            <p>
              <strong>Sipariş:</strong>{' '}
              #{seciliOdeme.siparisNo}
            </p>

            <p>
              <strong>Müşteri:</strong>{' '}
              {seciliOdeme.musteri}
            </p>

            <p>
              <strong>Ödeme Tutarı:</strong>{' '}
              {para(seciliOdeme.tutar)}
            </p>

            <p>
              <strong>Platform Komisyonu:</strong>{' '}
              {para(
                (seciliOdeme.tutar *
                  seciliOdeme.komisyonOrani) / 100
              )}
            </p>

            <p>
              <strong>Firma Payı:</strong>{' '}
              {para(
                seciliOdeme.tutar *
                  (1 - seciliOdeme.komisyonOrani / 100)
              )}
            </p>

            <p>
              <strong>Ödeme Yöntemi:</strong>{' '}
              {seciliOdeme.yontem}
            </p>

            <p>
              <strong>Durum:</strong>{' '}
              {seciliOdeme.durum}
            </p>

            <p>
              <strong>Tarih:</strong>{' '}
              {seciliOdeme.tarih}
            </p>

            <button
              type="button"
              onClick={() => setSeciliOdemeId(null)}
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

export default OdemeYonetimi