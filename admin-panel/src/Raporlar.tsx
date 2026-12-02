import { useState } from 'react'

type Donem = 'Haftalık' | 'Aylık' | 'Yıllık'

type RaporVerisi = {
  siparis: number
  tamamlanan: number
  islemHacmi: number
  komisyon: number
  grafik: { ad: string; siparis: number }[]
}

const raporlar: Record<Donem, RaporVerisi> = {
  Haftalık: {
    siparis: 42,
    tamamlanan: 31,
    islemHacmi: 38500,
    komisyon: 3850,
    grafik: [
      { ad: 'Pzt', siparis: 5 },
      { ad: 'Sal', siparis: 8 },
      { ad: 'Çar', siparis: 4 },
      { ad: 'Per', siparis: 7 },
      { ad: 'Cum', siparis: 9 },
      { ad: 'Cmt', siparis: 6 },
      { ad: 'Paz', siparis: 3 },
    ],
  },
  Aylık: {
    siparis: 180,
    tamamlanan: 152,
    islemHacmi: 165000,
    komisyon: 16500,
    grafik: [
      { ad: '1. Hafta', siparis: 38 },
      { ad: '2. Hafta', siparis: 47 },
      { ad: '3. Hafta', siparis: 42 },
      { ad: '4. Hafta', siparis: 53 },
    ],
  },
  Yıllık: {
    siparis: 2150,
    tamamlanan: 1920,
    islemHacmi: 1980000,
    komisyon: 198000,
    grafik: [
      { ad: 'Oca', siparis: 130 },
      { ad: 'Şub', siparis: 145 },
      { ad: 'Mar', siparis: 160 },
      { ad: 'Nis', siparis: 175 },
      { ad: 'May', siparis: 195 },
      { ad: 'Haz', siparis: 200 },
      { ad: 'Tem', siparis: 220 },
      { ad: 'Ağu', siparis: 210 },
      { ad: 'Eyl', siparis: 195 },
      { ad: 'Eki', siparis: 190 },
      { ad: 'Kas', siparis: 170 },
      { ad: 'Ara', siparis: 160 },
    ],
  },
}

const firmaPerformansi = [
  {
    id: 1,
    ad: 'Örnek Halı Yıkama',
    siparis: 85,
    tamamlanan: 76,
    puan: 4.8,
  },
  {
    id: 2,
    ad: 'Demo Temizlik',
    siparis: 62,
    tamamlanan: 54,
    puan: 4.6,
  },
  {
    id: 3,
    ad: 'Merkez Halı Yıkama',
    siparis: 33,
    tamamlanan: 22,
    puan: 4.4,
  },
]

const paraYaz = (deger: number) =>
  deger.toLocaleString('tr-TR', {
    style: 'currency',
    currency: 'TRY',
    maximumFractionDigits: 0,
  })

function Raporlar() {
  const [donem, setDonem] = useState<Donem>('Aylık')

  const veriler = raporlar[donem]

  const tamamlanmaOrani =
    veriler.siparis === 0
      ? 0
      : Math.round((veriler.tamamlanan / veriler.siparis) * 100)

  const enYuksek = Math.max(
    1,
    ...veriler.grafik.map((veri) => veri.siparis)
  )

  return (
    <div>
      <section className="content-card">
        <h2>Raporlar ve Analitik</h2>

        <p>
          Platformun siparişlerini, finansal performansını
          ve firma istatistiklerini inceleyebilirsiniz.
        </p>

        <p>
          <strong>Demo:</strong> Bu ekrandaki tüm istatistikler
          örnektir. Gerçek veriler backend bağlantısından
          sonra gösterilecektir.
        </p>

        <div style={{ marginTop: 20 }}>
          <label htmlFor="rapor-donem">
            <strong>Rapor Dönemi: </strong>
          </label>

          <select
            id="rapor-donem"
            value={donem}
            onChange={(e) => setDonem(e.target.value as Donem)}
            style={{
              padding: 12,
              border: '1px solid #cbd5e1',
              borderRadius: 8,
              marginLeft: 10,
            }}
          >
            <option value="Haftalık">Haftalık</option>
            <option value="Aylık">Aylık</option>
            <option value="Yıllık">Yıllık</option>
          </select>
        </div>
      </section>

      <div className="stats-grid" style={{ marginTop: 24 }}>
        <div className="stat-card">
          <h3>Toplam Sipariş</h3>
          <p>{veriler.siparis}</p>
        </div>

        <div className="stat-card">
          <h3>Tamamlanan Sipariş</h3>
          <p>{veriler.tamamlanan}</p>
        </div>

        <div className="stat-card">
          <h3>Toplam İşlem Hacmi</h3>
          <p style={{ fontSize: 25 }}>
            {paraYaz(veriler.islemHacmi)}
          </p>
        </div>

        <div className="stat-card">
          <h3>Platform Komisyonu</h3>
          <p style={{ fontSize: 25 }}>
            {paraYaz(veriler.komisyon)}
          </p>
        </div>
      </div>

      <section
        className="content-card"
        style={{ marginBottom: 24 }}
      >
        <h2>Sipariş İstatistikleri</h2>

        <p>
          Tamamlanma Oranı: <strong>%{tamamlanmaOrani}</strong>
        </p>

        <div
          style={{
            height: 12,
            background: '#e2e8f0',
            borderRadius: 10,
            overflow: 'hidden',
            marginBottom: 20,
          }}
        >
          <div
            style={{
              height: '100%',
              width: `${tamamlanmaOrani}%`,
              background: '#2563eb',
              borderRadius: 10,
            }}
          />
        </div>

        <h3>Sipariş Grafiği</h3>

        <div style={{ overflowX: 'auto' }}>
          <div
            style={{
              display: 'flex',
              alignItems: 'end',
              gap: 12,
              height: 250,
              minWidth: donem === 'Yıllık' ? 720 : 400,
              paddingTop: 25,
            }}
          >
            {veriler.grafik.map((veri) => (
              <div
                key={veri.ad}
                style={{
                  flex: 1,
                  minWidth: 35,
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  justifyContent: 'end',
                  height: '100%',
                  gap: 7,
                }}
              >
                <span style={{ fontSize: 12 }}>
                  {veri.siparis}
                </span>

                <div
                  title={`${veri.ad}: ${veri.siparis} sipariş`}
                  style={{
                    width: '75%',
                    height: `${
                      (veri.siparis / enYuksek) * 170
                    }px`,
                    background: '#2563eb',
                    borderRadius: '6px 6px 0 0',
                  }}
                />

                <span
                  style={{
                    fontSize: 11,
                    textAlign: 'center',
                    whiteSpace: 'nowrap',
                  }}
                >
                  {veri.ad}
                </span>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="content-card">
        <h2>Firma Performansı</h2>

        <p>
          Firmaların örnek sipariş sayıları, tamamlanan
          işlemleri ve kullanıcı puanları.
        </p>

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
                  'Firma',
                  'Toplam Sipariş',
                  'Tamamlanan',
                  'Tamamlanma Oranı',
                  'Ortalama Puan',
                ].map((baslik) => (
                  <th
                    key={baslik}
                    style={{
                      padding: 14,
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
              {firmaPerformansi.map((firma) => (
                <tr key={firma.id}>
                  <td style={{ padding: 14 }}>{firma.ad}</td>
                  <td style={{ padding: 14 }}>{firma.siparis}</td>
                  <td style={{ padding: 14 }}>
                    {firma.tamamlanan}
                  </td>
                  <td style={{ padding: 14 }}>
                    %
                    {Math.round(
                      (firma.tamamlanan / firma.siparis) * 100
                    )}
                  </td>
                  <td style={{ padding: 14 }}>
                    ⭐ {firma.puan}/5
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}

export default Raporlar