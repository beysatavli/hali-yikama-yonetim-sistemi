import { useState } from 'react'

type Asama =
  | 'Fiziksel Kontrol'
  | 'Müşteri Onayı Bekleniyor'
  | 'Ödeme Bekleniyor'
  | 'Yıkamada'
  | 'Leke İşlemi'
  | 'Kurutuluyor'
  | 'Kalite Kontrol'
  | 'Paketlendi'
  | 'Teslime Hazır'

type KaliteDurumu =
  | 'Kontrol Edilmedi'
  | 'Başarılı'
  | 'Tekrar İşlem Gerekli'

type Operasyon = {
  id: number
  musteri: string
  haliAdedi: number
  asama: Asama
  fiyatOnayi: boolean
  odemeOnaylandi: boolean
  kalite: KaliteDurumu
  gecmis: string[]
}

const asamalar: Asama[] = [
  'Fiziksel Kontrol',
  'Müşteri Onayı Bekleniyor',
  'Ödeme Bekleniyor',
  'Yıkamada',
  'Leke İşlemi',
  'Kurutuluyor',
  'Kalite Kontrol',
  'Paketlendi',
  'Teslime Hazır',
]

const ornekOperasyonlar: Operasyon[] = [
  {
    id: 1001,
    musteri: 'Ayşe Yılmaz',
    haliAdedi: 2,
    asama: 'Müşteri Onayı Bekleniyor',
    fiyatOnayi: false,
    odemeOnaylandi: false,
    kalite: 'Kontrol Edilmedi',
    gecmis: [
      'Sipariş oluşturuldu',
      'Halılar teslim alındı',
      'Fiziksel kontrol tamamlandı',
      'Müşteri onayı bekleniyor',
    ],
  },
  {
    id: 1002,
    musteri: 'Mehmet Demir',
    haliAdedi: 1,
    asama: 'Yıkamada',
    fiyatOnayi: true,
    odemeOnaylandi: true,
    kalite: 'Kontrol Edilmedi',
    gecmis: [
      'Fiziksel kontrol tamamlandı',
      'Müşteri nihai fiyatı onayladı',
      'Ödeme doğrulandı',
      'Yıkamaya alındı',
    ],
  },
  {
    id: 1003,
    musteri: 'Zeynep Kaya',
    haliAdedi: 3,
    asama: 'Kalite Kontrol',
    fiyatOnayi: true,
    odemeOnaylandi: true,
    kalite: 'Kontrol Edilmedi',
    gecmis: [
      'Müşteri nihai fiyatı onayladı',
      'Ödeme doğrulandı',
      'Yıkama tamamlandı',
      'Kurutma tamamlandı',
      'Kalite kontrole alındı',
    ],
  },
]

function YikamaOperasyonlari() {
  const [operasyonlar, setOperasyonlar] =
    useState<Operasyon[]>(ornekOperasyonlar)

  const [arama, setArama] = useState('')
  const [filtre, setFiltre] = useState('Tümü')
  const [seciliId, setSeciliId] = useState<number | null>(null)
  const [uyari, setUyari] = useState('')

  const secili = operasyonlar.find(
    (operasyon) => operasyon.id === seciliId
  )

  const filtrelenmis = operasyonlar.filter((operasyon) => {
    const aranan = arama.toLocaleLowerCase('tr-TR')

    return (
      (operasyon.musteri
        .toLocaleLowerCase('tr-TR')
        .includes(aranan) ||
        String(operasyon.id).includes(aranan)) &&
      (filtre === 'Tümü' || operasyon.asama === filtre)
    )
  })

  const bilgiGuncelle = (
    id: number,
    alan: 'fiyatOnayi' | 'odemeOnaylandi',
    deger: boolean
  ) => {
    setOperasyonlar((onceki) =>
      onceki.map((operasyon) => {
        if (operasyon.id !== id) return operasyon

        return {
          ...operasyon,
          [alan]: deger,
          gecmis: [
            ...operasyon.gecmis,
            alan === 'fiyatOnayi'
              ? deger
                ? 'Demo: Müşteri onayı doğrulandı olarak işaretlendi'
                : 'Demo: Müşteri onayı kaldırıldı'
              : deger
                ? 'Demo: Ödeme doğrulandı olarak işaretlendi'
                : 'Demo: Ödeme onayı kaldırıldı',
          ],
        }
      })
    )
    setUyari('')
  }

  const asamaGuncelle = (id: number, yeniAsama: Asama) => {
    const operasyon = operasyonlar.find((o) => o.id === id)
    if (!operasyon) return

    const yeniIndex = asamalar.indexOf(yeniAsama)
    const yikamaIndex = asamalar.indexOf('Yıkamada')

    if (
      yeniIndex >= yikamaIndex &&
      (!operasyon.fiyatOnayi || !operasyon.odemeOnaylandi)
    ) {
      setUyari(
        'Yıkama başlayabilmesi için müşteri fiyat onayı ve ödeme doğrulaması gereklidir.'
      )
      return
    }

    if (
      (yeniAsama === 'Paketlendi' ||
        yeniAsama === 'Teslime Hazır') &&
      operasyon.kalite !== 'Başarılı'
    ) {
      setUyari(
        'Paketleme ve teslimata hazırlama için kalite kontrol başarılı olmalıdır.'
      )
      return
    }

    setOperasyonlar((onceki) =>
      onceki.map((o) =>
        o.id === id
          ? {
              ...o,
              asama: yeniAsama,
              gecmis: [
                ...o.gecmis,
                `Demo: Operasyon aşaması ${yeniAsama} olarak değiştirildi`,
              ],
            }
          : o
      )
    )
    setUyari('')
  }

  const kaliteGuncelle = (
    id: number,
    yeniKalite: KaliteDurumu
  ) => {
    setOperasyonlar((onceki) =>
      onceki.map((o) =>
        o.id === id
          ? {
              ...o,
              kalite: yeniKalite,
              asama:
                yeniKalite === 'Tekrar İşlem Gerekli'
                  ? 'Yıkamada'
                  : o.asama,
              gecmis: [
                ...o.gecmis,
                `Demo: Kalite kontrol ${yeniKalite}`,
              ],
            }
          : o
      )
    )
    setUyari('')
  }

  const alanStili = {
    width: '100%',
    padding: 11,
    border: '1px solid #cbd5e1',
    borderRadius: 8,
    marginTop: 7,
    marginBottom: 18,
  }

  return (
    <section className="content-card">
      <h2>Yıkama Operasyonları</h2>

      <p>
        Halıların fiziksel kontrol, onay, ödeme,
        yıkama, kurutma ve kalite kontrol süreçlerini yönetin.
      </p>

      <p>
        <strong>Demo:</strong> Buradaki onay ve ödeme
        işaretleri gerçek müşteri onayı veya ödeme doğrulaması
        değildir. Backend bağlantısından sonra bu bilgiler
        yetkili sistemden alınacaktır.
      </p>

      <div style={{
        display: 'flex',
        gap: 12,
        flexWrap: 'wrap',
        marginBottom: 24,
      }}>
        <input
          placeholder="Müşteri veya sipariş numarası ara..."
          aria-label="Operasyon ara"
          value={arama}
          onChange={(e) => setArama(e.target.value)}
          style={{
            ...alanStili,
            flex: 1,
            minWidth: 220,
            width: 'auto',
            margin: 0,
          }}
        />

        <select
          aria-label="Operasyon filtresi"
          value={filtre}
          onChange={(e) => setFiltre(e.target.value)}
          style={{
            ...alanStili,
            width: 'auto',
            margin: 0,
          }}
        >
          <option value="Tümü">Tüm Aşamalar</option>
          {asamalar.map((asama) => (
            <option key={asama} value={asama}>
              {asama}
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
                'Sipariş',
                'Müşteri',
                'Halı Adedi',
                'Operasyon Aşaması',
                'Fiyat Onayı',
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
            {filtrelenmis.map((o) => (
              <tr key={o.id}>
                <td style={{ padding: 12 }}>#{o.id}</td>
                <td style={{ padding: 12 }}>{o.musteri}</td>
                <td style={{ padding: 12 }}>{o.haliAdedi}</td>
                <td style={{ padding: 12 }}>{o.asama}</td>
                <td style={{ padding: 12 }}>
                  {o.fiyatOnayi ? 'Onaylandı' : 'Bekleniyor'}
                </td>
                <td style={{ padding: 12 }}>
                  {o.odemeOnaylandi ? 'Doğrulandı' : 'Bekleniyor'}
                </td>
                <td style={{ padding: 12 }}>
                  <button
                    type="button"
                    onClick={() => {
                      setSeciliId(o.id)
                      setUyari('')
                    }}
                  >
                    Detay / Yönet
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {filtrelenmis.length === 0 && (
          <p style={{ textAlign: 'center', padding: 25 }}>
            Uygun operasyon bulunamadı.
          </p>
        )}
      </div>

      {secili && (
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
            aria-label="Operasyon Detayları"
            style={{
              width: '100%',
              maxWidth: 540,
              maxHeight: '85vh',
              overflowY: 'auto',
              background: 'white',
              borderRadius: 14,
              padding: 28,
            }}
          >
            <h2>Operasyon #{secili.id}</h2>
            <p><strong>Müşteri:</strong> {secili.musteri}</p>
            <p><strong>Halı Adedi:</strong> {secili.haliAdedi}</p>

            <label style={{
              display: 'flex',
              alignItems: 'center',
              gap: 10,
              marginBottom: 12,
            }}>
              <input
                type="checkbox"
                checked={secili.fiyatOnayi}
                onChange={(e) =>
                  bilgiGuncelle(
                    secili.id,
                    'fiyatOnayi',
                    e.target.checked
                  )
                }
              />
              Müşteri nihai fiyat onayı (Demo)
            </label>

            <label style={{
              display: 'flex',
              alignItems: 'center',
              gap: 10,
              marginBottom: 20,
            }}>
              <input
                type="checkbox"
                checked={secili.odemeOnaylandi}
                onChange={(e) =>
                  bilgiGuncelle(
                    secili.id,
                    'odemeOnaylandi',
                    e.target.checked
                  )
                }
              />
              Ödeme doğrulandı (Demo)
            </label>

            <label htmlFor="operasyon-asama">
              <strong>Operasyon Aşaması</strong>
            </label>

            <select
              id="operasyon-asama"
              value={secili.asama}
              onChange={(e) =>
                asamaGuncelle(
                  secili.id,
                  e.target.value as Asama
                )
              }
              style={alanStili}
            >
              {asamalar.map((asama) => (
                <option key={asama} value={asama}>
                  {asama}
                </option>
              ))}
            </select>

            <label htmlFor="operasyon-kalite">
              <strong>Kalite Kontrol Sonucu</strong>
            </label>

            <select
              id="operasyon-kalite"
              value={secili.kalite}
              onChange={(e) =>
                kaliteGuncelle(
                  secili.id,
                  e.target.value as KaliteDurumu
                )
              }
              style={alanStili}
            >
              <option value="Kontrol Edilmedi">
                Kontrol Edilmedi
              </option>
              <option value="Başarılı">Başarılı</option>
              <option value="Tekrar İşlem Gerekli">
                Tekrar İşlem Gerekli
              </option>
            </select>

            {uyari && (
              <p role="alert" style={{
                color: '#b91c1c',
                fontWeight: 600,
              }}>
                {uyari}
              </p>
            )}

            <h3>İşlem Geçmişi</h3>

            <ol style={{ lineHeight: 1.9, paddingLeft: 24 }}>
              {secili.gecmis.map((islem, index) => (
                <li key={index}>{islem}</li>
              ))}
            </ol>

            <button
              type="button"
              onClick={() => {
                setSeciliId(null)
                setUyari('')
              }}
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

export default YikamaOperasyonlari