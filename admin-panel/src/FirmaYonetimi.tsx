import { useEffect, useState } from 'react'

type Firma = {
  id: number
  ad: string
  yetkili: string
  telefon: string
  ilce: string
  durum: 'Beklemede' | 'Onaylandı' | 'Reddedildi'
}



function FirmaYonetimi() {
  const [firmalar, setFirmalar] = useState<Firma[]>([])
  useEffect(() => {
  fetch('http://127.0.0.1:8000/api/vendors/')
    .then((response) => {
      if (!response.ok) {
        throw new Error('Firma verileri alınamadı')
      }
      return response.json()
    })
    .then((data) => {
  const gelenFirmalar: Firma[] = data.map((firma: {
    id: number
    company_name: string
    phone_number: string
    status: string
  }) => ({
    id: firma.id,
    ad: firma.company_name,
    yetkili: '—',
    telefon: firma.phone_number,
    ilce: '—',
    durum:
      firma.status === 'approved'
        ? 'Onaylandı'
        : firma.status === 'rejected'
          ? 'Reddedildi'
          : 'Beklemede',
  }))

  setFirmalar(gelenFirmalar)
})
    .catch((error) => {
      console.error('API hatası:', error)
    })
}, [])
  const [arama, setArama] = useState('')
  const [filtre, setFiltre] = useState('Tümü')
  const [seciliFirma, setSeciliFirma] = useState<Firma | null>(null)

  const durumGuncelle = async (
  id: number,
  yeniDurum: Firma['durum']
) => {
  const apiDurum =
    yeniDurum === 'Onaylandı' ? 'approved' : 'rejected'

  try {
    const response = await fetch(
      `http://127.0.0.1:8000/api/vendors/${id}/review`,
      {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          status: apiDurum,
          review_note:
            apiDurum === 'approved'
              ? 'Firma başvurusu onaylandı.'
              : 'Firma başvurusu reddedildi.',
        }),
      }
    )

    if (!response.ok) {
      throw new Error('Firma durumu güncellenemedi.')
    }

    setFirmalar((onceki) =>
      onceki.map((firma) =>
        firma.id === id
          ? { ...firma, durum: yeniDurum }
          : firma
      )
    )

    setSeciliFirma((onceki) =>
      onceki?.id === id
        ? { ...onceki, durum: yeniDurum }
        : onceki
    )
  } catch (error) {
    console.error('API hatası:', error)
    alert('Firma durumu güncellenirken hata oluştu.')
  }
}

  const filtrelenmisFirmalar = firmalar.filter((firma) => {
    const aranan = arama.toLocaleLowerCase('tr-TR')

    const aramaUyuyor =
      firma.ad.toLocaleLowerCase('tr-TR').includes(aranan) ||
      firma.ilce.toLocaleLowerCase('tr-TR').includes(aranan) ||
      firma.yetkili.toLocaleLowerCase('tr-TR').includes(aranan)

    const durumUyuyor =
      filtre === 'Tümü' || firma.durum === filtre

    return aramaUyuyor && durumUyuyor
  })

  return (
    <section className="content-card">
      <h2>Firma Yönetimi</h2>

      <p>
        Firma başvurularını inceleyebilir, arayabilir
        ve durumlarına göre filtreleyebilirsiniz.
      </p>

      <p>
        <strong>Demo:</strong> İşlemler henüz backend'e
        kaydedilmiyor.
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
          placeholder="Firma, yetkili veya ilçe ara..."
          value={arama}
          onChange={(e) => setArama(e.target.value)}
          style={{
            padding: 12,
            borderRadius: 8,
            border: '1px solid #cbd5e1',
            flex: 1,
            minWidth: 200,
            fontSize: 14,
          }}
        />

        <select
          value={filtre}
          onChange={(e) => setFiltre(e.target.value)}
          style={{
            padding: 12,
            borderRadius: 8,
            border: '1px solid #cbd5e1',
            fontSize: 14,
          }}
        >
          <option value="Tümü">Tüm Firmalar</option>
          <option value="Beklemede">Beklemede</option>
          <option value="Onaylandı">Onaylandı</option>
          <option value="Reddedildi">Reddedildi</option>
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
                'Firma',
                'Yetkili',
                'Telefon',
                'İlçe',
                'Durum',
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
            {filtrelenmisFirmalar.map((firma) => (
              <tr key={firma.id}>
                <td style={{ padding: 12 }}>{firma.ad}</td>
                <td style={{ padding: 12 }}>{firma.yetkili}</td>
                <td style={{ padding: 12 }}>{firma.telefon}</td>
                <td style={{ padding: 12 }}>{firma.ilce}</td>

                <td style={{ padding: 12 }}>
                  <span
                    style={{
                      padding: '6px 10px',
                      borderRadius: 8,
                      background:
                        firma.durum === 'Onaylandı'
                          ? '#dcfce7'
                          : firma.durum === 'Reddedildi'
                            ? '#fee2e2'
                            : '#fef3c7',
                      color:
                        firma.durum === 'Onaylandı'
                          ? '#166534'
                          : firma.durum === 'Reddedildi'
                            ? '#991b1b'
                            : '#92400e',
                    }}
                  >
                    {firma.durum}
                  </span>
                </td>

                <td style={{ padding: 12 }}>
                  <div
                    style={{
                      display: 'flex',
                      gap: 6,
                      flexWrap: 'wrap',
                    }}
                  >
                    <button
                      onClick={() => setSeciliFirma(firma)}
                    >
                      Detay
                    </button>

                    {firma.durum === 'Beklemede' && (
                      <>
                        <button
                          onClick={() =>
                            durumGuncelle(firma.id, 'Onaylandı')
                          }
                        >
                          Onayla
                        </button>

                        <button
                          onClick={() =>
                            durumGuncelle(firma.id, 'Reddedildi')
                          }
                        >
                          Reddet
                        </button>
                      </>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {filtrelenmisFirmalar.length === 0 && (
          <p style={{ textAlign: 'center', padding: 25 }}>
            Aramanıza uygun firma bulunamadı.
          </p>
        )}
      </div>

      {seciliFirma && (
        <div
          role="presentation"
          onClick={() => setSeciliFirma(null)}
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(15, 23, 42, 0.5)',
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
            aria-label="Firma Detayları"
            onClick={(e) => e.stopPropagation()}
            style={{
              background: 'white',
              padding: 30,
              borderRadius: 15,
              width: '100%',
              maxWidth: 450,
              boxShadow: '0 15px 40px rgba(0,0,0,0.15)',
            }}
          >
            <h2>Firma Detayları</h2>

            <p><strong>Firma:</strong> {seciliFirma.ad}</p>
            <p><strong>Yetkili:</strong> {seciliFirma.yetkili}</p>
            <p><strong>Telefon:</strong> {seciliFirma.telefon}</p>
            <p><strong>İlçe:</strong> {seciliFirma.ilce}</p>
            <p><strong>Durum:</strong> {seciliFirma.durum}</p>

            <button
              onClick={() => setSeciliFirma(null)}
              style={{
                marginTop: 15,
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

export default FirmaYonetimi