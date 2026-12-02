import { useState } from 'react'

type Sikayet = {
  id: number
  musteri: string
  firma: string
  siparisNo: number
  konu: string
  aciklama: string
  tarih: string
  durum: 'Beklemede' | 'İnceleniyor' | 'Çözüldü'
}

type Yorum = {
  id: number
  musteri: string
  firma: string
  puan: number
  yorum: string
  durum: 'Yayında' | 'İncelemede' | 'Gizlendi'
}

const ornekSikayetler: Sikayet[] = [
  {
    id: 1,
    musteri: 'Ayşe Yılmaz',
    firma: 'Örnek Halı Yıkama',
    siparisNo: 1001,
    konu: 'Leke Çıkmadı',
    aciklama: 'Halıdaki kahve lekesi tamamen temizlenmemiş.',
    tarih: '14.10.2026',
    durum: 'Beklemede',
  },
  {
    id: 2,
    musteri: 'Zeynep Kaya',
    firma: 'Demo Temizlik',
    siparisNo: 1003,
    konu: 'Teslimat Gecikmesi',
    aciklama: 'Sipariş belirtilen tarihten sonra teslim edildi.',
    tarih: '15.10.2026',
    durum: 'İnceleniyor',
  },
]

const ornekYorumlar: Yorum[] = [
  {
    id: 1,
    musteri: 'Mehmet Demir',
    firma: 'Demo Temizlik',
    puan: 5,
    yorum: 'Hizmetten memnun kaldım.',
    durum: 'Yayında',
  },
  {
    id: 2,
    musteri: 'Ayşe Yılmaz',
    firma: 'Örnek Halı Yıkama',
    puan: 2,
    yorum: 'Temizlik beklentimi karşılamadı.',
    durum: 'İncelemede',
  },
]

function SikayetYonetimi() {
  const [aktifSekme, setAktifSekme] = useState<'Şikâyetler' | 'Yorumlar'>(
    'Şikâyetler'
  )

  const [sikayetler, setSikayetler] =
    useState<Sikayet[]>(ornekSikayetler)

  const [yorumlar, setYorumlar] =
    useState<Yorum[]>(ornekYorumlar)

  const [arama, setArama] = useState('')
  const [filtre, setFiltre] = useState('Tümü')
  const [seciliSikayet, setSeciliSikayet] = useState<Sikayet | null>(null)

  const sikayetDurumuGuncelle = (
    id: number,
    durum: Sikayet['durum']
  ) => {
    setSikayetler((onceki) =>
      onceki.map((s) => s.id === id ? { ...s, durum } : s)
    )

    setSeciliSikayet((onceki) =>
      onceki?.id === id ? { ...onceki, durum } : onceki
    )
  }

  const yorumDurumuGuncelle = (
    id: number,
    durum: Yorum['durum']
  ) => {
    setYorumlar((onceki) =>
      onceki.map((y) => y.id === id ? { ...y, durum } : y)
    )
  }

  const filtrelenmisSikayetler = sikayetler.filter((s) => {
    const aranan = arama.toLocaleLowerCase('tr-TR')

    const eslesiyor = [s.musteri, s.firma, s.konu, String(s.siparisNo)]
      .some((deger) =>
        deger.toLocaleLowerCase('tr-TR').includes(aranan)
      )

    return eslesiyor && (filtre === 'Tümü' || s.durum === filtre)
  })

  const filtrelenmisYorumlar = yorumlar.filter((y) => {
    const aranan = arama.toLocaleLowerCase('tr-TR')

    const eslesiyor = [y.musteri, y.firma, y.yorum]
      .some((deger) =>
        deger.toLocaleLowerCase('tr-TR').includes(aranan)
      )

    return eslesiyor && (filtre === 'Tümü' || y.durum === filtre)
  })

  const hucreStili = {
    padding: 12,
    borderBottom: '1px solid #e2e8f0',
    textAlign: 'left' as const,
  }

  return (
    <section className="content-card">
      <h2>Şikâyetler ve Yorumlar</h2>

      <p>
        Müşteri şikâyetlerini takip edebilir ve yorumları
        denetleyebilirsiniz.
      </p>

      <p>
        <strong>Demo:</strong> Veriler örnektir. Yapılan değişiklikler
        henüz backend'e kaydedilmez.
      </p>

      <div style={{ display: 'flex', gap: 12, marginBottom: 22 }}>
        {(['Şikâyetler', 'Yorumlar'] as const).map((sekme) => (
          <button
            key={sekme}
            type="button"
            onClick={() => {
              setAktifSekme(sekme)
              setArama('')
              setFiltre('Tümü')
            }}
            style={{
              padding: '12px 20px',
              background: aktifSekme === sekme ? '#2563eb' : '#e2e8f0',
              color: aktifSekme === sekme ? 'white' : '#334155',
              border: 'none',
              borderRadius: 8,
              cursor: 'pointer',
            }}
          >
            {sekme}
          </button>
        ))}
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
          placeholder="Müşteri, firma veya konu ara..."
          style={{
            flex: 1,
            minWidth: 200,
            padding: 12,
            borderRadius: 8,
            border: '1px solid #cbd5e1',
          }}
        />

        <select
          value={filtre}
          onChange={(e) => setFiltre(e.target.value)}
          style={{
            padding: 12,
            borderRadius: 8,
            border: '1px solid #cbd5e1',
          }}
        >
          <option value="Tümü">Tüm Durumlar</option>

          {aktifSekme === 'Şikâyetler' ? (
            <>
              <option value="Beklemede">Beklemede</option>
              <option value="İnceleniyor">İnceleniyor</option>
              <option value="Çözüldü">Çözüldü</option>
            </>
          ) : (
            <>
              <option value="Yayında">Yayında</option>
              <option value="İncelemede">İncelemede</option>
              <option value="Gizlendi">Gizlendi</option>
            </>
          )}
        </select>
      </div>

      <div style={{ overflowX: 'auto' }}>
        {aktifSekme === 'Şikâyetler' ? (
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr>
                {[
                  'Sipariş',
                  'Müşteri',
                  'Firma',
                  'Konu',
                  'Durum',
                  'İşlem',
                ].map((baslik) => (
                  <th key={baslik} style={hucreStili}>
                    {baslik}
                  </th>
                ))}
              </tr>
            </thead>

            <tbody>
              {filtrelenmisSikayetler.map((s) => (
                <tr key={s.id}>
                  <td style={hucreStili}>#{s.siparisNo}</td>
                  <td style={hucreStili}>{s.musteri}</td>
                  <td style={hucreStili}>{s.firma}</td>
                  <td style={hucreStili}>{s.konu}</td>
                  <td style={hucreStili}>{s.durum}</td>
                  <td style={hucreStili}>
                    <button
                      type="button"
                      onClick={() => setSeciliSikayet(s)}
                    >
                      Detay
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead>
              <tr>
                {[
                  'Müşteri',
                  'Firma',
                  'Puan',
                  'Yorum',
                  'Durum',
                  'İşlemler',
                ].map((baslik) => (
                  <th key={baslik} style={hucreStili}>
                    {baslik}
                  </th>
                ))}
              </tr>
            </thead>

            <tbody>
              {filtrelenmisYorumlar.map((y) => (
                <tr key={y.id}>
                  <td style={hucreStili}>{y.musteri}</td>
                  <td style={hucreStili}>{y.firma}</td>
                  <td style={hucreStili}>{y.puan}/5</td>
                  <td style={hucreStili}>{y.yorum}</td>
                  <td style={hucreStili}>{y.durum}</td>

                  <td style={hucreStili}>
                    {y.durum !== 'Gizlendi' ? (
                      <button
                        type="button"
                        onClick={() =>
                          yorumDurumuGuncelle(y.id, 'Gizlendi')
                        }
                      >
                        Gizle
                      </button>
                    ) : (
                      <button
                        type="button"
                        onClick={() =>
                          yorumDurumuGuncelle(y.id, 'Yayında')
                        }
                      >
                        Yayınla
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {(aktifSekme === 'Şikâyetler'
          ? filtrelenmisSikayetler.length === 0
          : filtrelenmisYorumlar.length === 0) && (
          <p style={{ padding: 24, textAlign: 'center' }}>
            Aramanıza uygun kayıt bulunamadı.
          </p>
        )}
      </div>

      {seciliSikayet && (
        <div
          role="presentation"
          onClick={() => setSeciliSikayet(null)}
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
            aria-label="Şikâyet Detayları"
            onClick={(e) => e.stopPropagation()}
            style={{
              background: 'white',
              borderRadius: 14,
              padding: 28,
              width: '100%',
              maxWidth: 480,
            }}
          >
            <h2>Şikâyet Detayları</h2>

            <p><strong>Sipariş:</strong> #{seciliSikayet.siparisNo}</p>
            <p><strong>Müşteri:</strong> {seciliSikayet.musteri}</p>
            <p><strong>Firma:</strong> {seciliSikayet.firma}</p>
            <p><strong>Konu:</strong> {seciliSikayet.konu}</p>
            <p><strong>Tarih:</strong> {seciliSikayet.tarih}</p>
            <p><strong>Açıklama:</strong> {seciliSikayet.aciklama}</p>
            <p><strong>Durum:</strong> {seciliSikayet.durum}</p>

            <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
              {seciliSikayet.durum === 'Beklemede' && (
                <button
                  type="button"
                  onClick={() =>
                    sikayetDurumuGuncelle(
                      seciliSikayet.id,
                      'İnceleniyor'
                    )
                  }
                >
                  İncelemeye Al
                </button>
              )}

              {seciliSikayet.durum !== 'Çözüldü' && (
                <button
                  type="button"
                  onClick={() =>
                    sikayetDurumuGuncelle(
                      seciliSikayet.id,
                      'Çözüldü'
                    )
                  }
                >
                  Çözüldü Olarak İşaretle
                </button>
              )}

              <button
                type="button"
                onClick={() => setSeciliSikayet(null)}
                style={{
                  background: '#2563eb',
                  color: 'white',
                  border: 'none',
                  borderRadius: 8,
                  padding: '10px 18px',
                  cursor: 'pointer',
                }}
              >
                Kapat
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  )
}

export default SikayetYonetimi