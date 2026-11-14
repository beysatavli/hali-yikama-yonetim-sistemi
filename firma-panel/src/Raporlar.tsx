import { useState } from 'react'

type SiparisDurumu =
  | 'Bekleyen'
  | 'Yıkamada'
  | 'Hazır'
  | 'Teslim Edildi'

type RaporKaydi = {
  id: number
  tarih: string
  musteri: string
  durum: SiparisDurumu
  tutar: number
  odendi: boolean
}

const ornekKayitlar: RaporKaydi[] = [
  {
    id: 1001,
    tarih: '2026-07-08',
    musteri: 'Ayşe Yılmaz',
    durum: 'Teslim Edildi',
    tutar: 1200,
    odendi: true,
  },
  {
    id: 1002,
    tarih: '2026-07-19',
    musteri: 'Mehmet Demir',
    durum: 'Teslim Edildi',
    tutar: 950,
    odendi: true,
  },
  {
    id: 1003,
    tarih: '2026-08-05',
    musteri: 'Zeynep Kaya',
    durum: 'Teslim Edildi',
    tutar: 1800,
    odendi: true,
  },
  {
    id: 1004,
    tarih: '2026-08-22',
    musteri: 'Ali Çelik',
    durum: 'Yıkamada',
    tutar: 700,
    odendi: true,
  },
  {
    id: 1005,
    tarih: '2026-09-12',
    musteri: 'Elif Şahin',
    durum: 'Teslim Edildi',
    tutar: 1500,
    odendi: true,
  },
  {
    id: 1006,
    tarih: '2026-09-25',
    musteri: 'Can Arslan',
    durum: 'Hazır',
    tutar: 850,
    odendi: true,
  },
  {
    id: 1007,
    tarih: '2026-10-03',
    musteri: 'Deniz Yıldız',
    durum: 'Bekleyen',
    tutar: 1100,
    odendi: false,
  },
  {
    id: 1008,
    tarih: '2026-10-10',
    musteri: 'Ece Demir',
    durum: 'Yıkamada',
    tutar: 1350,
    odendi: true,
  },
  {
    id: 1009,
    tarih: '2026-10-14',
    musteri: 'Burak Kaya',
    durum: 'Teslim Edildi',
    tutar: 1600,
    odendi: true,
  },
]

const durumlar: SiparisDurumu[] = [
  'Bekleyen',
  'Yıkamada',
  'Hazır',
  'Teslim Edildi',
]

const para = (tutar: number) =>
  new Intl.NumberFormat('tr-TR', {
    style: 'currency',
    currency: 'TRY',
  }).format(tutar)

function Raporlar() {
  const [baslangic, setBaslangic] = useState('2026-07-01')
  const [bitis, setBitis] = useState('2026-10-31')

  const [donem, setDonem] = useState('Tümü')

  const filtrelenmis = ornekKayitlar.filter((kayit) => {
    const tarihUygun =
      (!baslangic || kayit.tarih >= baslangic) &&
      (!bitis || kayit.tarih <= bitis)

    const durumUygun =
      donem === 'Tümü' || kayit.durum === donem

    return tarihUygun && durumUygun
  })

  const toplamSiparis = filtrelenmis.length

  const tamamlananSiparis = filtrelenmis.filter(
    (kayit) => kayit.durum === 'Teslim Edildi'
  ).length

  const toplamGelir = filtrelenmis
    .filter((kayit) => kayit.odendi)
    .reduce((toplam, kayit) => toplam + kayit.tutar, 0)

  const komisyonOrani = 0.1
  const toplamKomisyon = toplamGelir * komisyonOrani
  const netKazanc = toplamGelir - toplamKomisyon

  const durumDagilimi = durumlar.map((durum) => ({
    durum,
    adet: filtrelenmis.filter(
      (kayit) => kayit.durum === durum
    ).length,
  }))

  const aylikGelirler = Object.entries(
    filtrelenmis
      .filter((kayit) => kayit.odendi)
      .reduce<Record<string, number>>((sonuc, kayit) => {
        const ay = kayit.tarih.slice(0, 7)
        sonuc[ay] = (sonuc[ay] || 0) + kayit.tutar
        return sonuc
      }, {})
  )
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([ay, gelir]) => ({ ay, gelir }))

  const enYuksekGelir = Math.max(
    1,
    ...aylikGelirler.map((item) => item.gelir)
  )

  const kartlar = [
    {
      baslik: 'Toplam Sipariş',
      deger: String(toplamSiparis),
      renk: '#0f766e',
    },
    {
      baslik: 'Tamamlanan Sipariş',
      deger: String(tamamlananSiparis),
      renk: '#166534',
    },
    {
      baslik: 'Toplam Gelir',
      deger: para(toplamGelir),
      renk: '#0369a1',
    },
    {
      baslik: 'Net Kazanç',
      deger: para(netKazanc),
      renk: '#7c3aed',
    },
  ]

  const inputStili = {
    padding: 11,
    border: '1px solid #cbd5e1',
    borderRadius: 8,
    fontFamily: 'inherit',
  }

  return (
    <section className="content-card">
      <h2>Firma Raporları</h2>

      <p>
        Sipariş performansınızı ve finansal sonuçlarınızı
        seçtiğiniz tarih aralığında inceleyin.
      </p>

      <p>
        <strong>Demo:</strong> Bu sayfadaki bütün veriler
        örnektir. Diğer ekranlarda yaptığınız değişiklikler
        henüz bu raporlara yansımaz.
      </p>

      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          gap: 14,
          marginTop: 22,
          marginBottom: 28,
          alignItems: 'end',
        }}
      >
        <label
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: 7,
          }}
        >
          Başlangıç Tarihi
          <input
            type="date"
            value={baslangic}
            max={bitis || undefined}
            onChange={(e) => setBaslangic(e.target.value)}
            style={inputStili}
          />
        </label>

        <label
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: 7,
          }}
        >
          Bitiş Tarihi
          <input
            type="date"
            value={bitis}
            min={baslangic || undefined}
            onChange={(e) => setBitis(e.target.value)}
            style={inputStili}
          />
        </label>

        <label
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: 7,
          }}
        >
          Sipariş Durumu
          <select
            value={donem}
            onChange={(e) => setDonem(e.target.value)}
            style={inputStili}
          >
            <option value="Tümü">Tüm Durumlar</option>
            {durumlar.map((durum) => (
              <option key={durum} value={durum}>
                {durum}
              </option>
            ))}
          </select>
        </label>

        <button
          type="button"
          onClick={() => {
            setBaslangic('2026-07-01')
            setBitis('2026-10-31')
            setDonem('Tümü')
          }}
          style={{ padding: '11px 16px' }}
        >
          Filtreleri Sıfırla
        </button>
      </div>

      <div
        style={{
          display: 'grid',
          gridTemplateColumns:
            'repeat(auto-fit, minmax(180px, 1fr))',
          gap: 16,
          marginBottom: 28,
        }}
      >
        {kartlar.map((kart) => (
          <div
            key={kart.baslik}
            style={{
              padding: 20,
              borderRadius: 12,
              background: '#f8fafc',
              border: '1px solid #e2e8f0',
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
                margin: 0,
                color: kart.renk,
              }}
            >
              {kart.deger}
            </h2>
          </div>
        ))}
      </div>

      <div
        style={{
          display: 'grid',
          gridTemplateColumns:
            'repeat(auto-fit, minmax(290px, 1fr))',
          gap: 20,
          marginBottom: 28,
        }}
      >
        <div
          style={{
            border: '1px solid #e2e8f0',
            padding: 22,
            borderRadius: 12,
          }}
        >
          <h3>Sipariş Durumları</h3>

          {durumDagilimi.map((item) => {
            const yuzde =
              toplamSiparis > 0
                ? (item.adet / toplamSiparis) * 100
                : 0

            return (
              <div
                key={item.durum}
                style={{ marginBottom: 20 }}
              >
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    marginBottom: 7,
                  }}
                >
                  <span>{item.durum}</span>
                  <strong>{item.adet}</strong>
                </div>

                <div
                  style={{
                    width: '100%',
                    height: 13,
                    background: '#e2e8f0',
                    borderRadius: 10,
                    overflow: 'hidden',
                  }}
                >
                  <div
                    style={{
                      width: `${yuzde}%`,
                      height: '100%',
                      background:
                        item.durum === 'Teslim Edildi'
                          ? '#16a34a'
                          : item.durum === 'Yıkamada'
                            ? '#0284c7'
                            : item.durum === 'Hazır'
                              ? '#7c3aed'
                              : '#f59e0b',
                    }}
                  />
                </div>
              </div>
            )
          })}
        </div>

        <div
          style={{
            border: '1px solid #e2e8f0',
            padding: 22,
            borderRadius: 12,
          }}
        >
          <h3>Aylık Gelir Grafiği</h3>

          {aylikGelirler.length === 0 ? (
            <p>Seçilen dönemde tahsilat bulunamadı.</p>
          ) : (
            <div
              style={{
                display: 'flex',
                alignItems: 'end',
                gap: 16,
                height: 240,
                paddingTop: 20,
                overflowX: 'auto',
              }}
            >
              {aylikGelirler.map((item) => (
                <div
                  key={item.ay}
                  style={{
                    minWidth: 80,
                    flex: 1,
                    height: '100%',
                    display: 'flex',
                    flexDirection: 'column',
                    justifyContent: 'end',
                    alignItems: 'center',
                    gap: 8,
                  }}
                >
                  <strong style={{ fontSize: 12 }}>
                    {para(item.gelir)}
                  </strong>

                  <div
                    title={`${item.ay}: ${para(item.gelir)}`}
                    style={{
                      width: '65%',
                      height: `${
                        (item.gelir / enYuksekGelir) * 160
                      }px`,
                      background: '#00897b',
                      borderRadius: '8px 8px 0 0',
                    }}
                  />

                  <span style={{ fontSize: 12 }}>
                    {item.ay.slice(5)}/{item.ay.slice(2, 4)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <h3>Finansal Özet</h3>

      <div
        style={{
          border: '1px solid #e2e8f0',
          borderRadius: 12,
          padding: 20,
          marginBottom: 25,
        }}
      >
        <p>
          <strong>Toplam Tahsilat:</strong>{' '}
          {para(toplamGelir)}
        </p>

        <p>
          <strong>Platform Komisyonu (%10):</strong>{' '}
          {para(toplamKomisyon)}
        </p>

        <p>
          <strong>Net Kazanç:</strong>{' '}
          {para(netKazanc)}
        </p>
      </div>

      <h3>Sipariş Raporu</h3>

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
                'Sipariş',
                'Tarih',
                'Müşteri',
                'Durum',
                'Tutar',
                'Ödeme',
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
            {filtrelenmis.map((kayit) => (
              <tr key={kayit.id}>
                <td style={{ padding: 12 }}>
                  #{kayit.id}
                </td>
                <td style={{ padding: 12 }}>
                  {kayit.tarih}
                </td>
                <td style={{ padding: 12 }}>
                  {kayit.musteri}
                </td>
                <td style={{ padding: 12 }}>
                  {kayit.durum}
                </td>
                <td style={{ padding: 12 }}>
                  {para(kayit.tutar)}
                </td>
                <td style={{ padding: 12 }}>
                  {kayit.odendi ? 'Ödendi' : 'Bekliyor'}
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {filtrelenmis.length === 0 && (
          <p
            style={{
              textAlign: 'center',
              padding: 24,
            }}
          >
            Seçilen filtrelere uygun sipariş bulunamadı.
          </p>
        )}
      </div>
    </section>
  )
}

export default Raporlar