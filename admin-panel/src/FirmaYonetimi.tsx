import { useEffect, useState, type FormEvent } from 'react'
import { request } from './api'
import { LoadState } from './AdminListControls'
import { useAdminData } from './adminData'

type Firma = {
  id: number
  ad: string
  ownerId?: number
  telefon: string
  durum: 'Taslak' | 'Beklemede' | 'Onaylandı' | 'Reddedildi' | 'Askıya Alındı' | 'Pasif' | 'Bilinmiyor'
}



function FirmaYonetimi({ token }: { token: string }) {
  const [gerekce, setGerekce] = useState('')
  const [durumHatasi, setDurumHatasi] = useState('')
  const [durumMesaji, setDurumMesaji] = useState('')
  const [durumFormu, setDurumFormu] = useState(false)
  const [hata, setHata] = useState('')
  const [islem, setIslem] = useState<number | null>(null)
  const [firmalar, setFirmalar] = useState<Firma[]>([])
  useEffect(() => {
  let iptal = false
  request<{ id: number; company_name: string; phone_number: string; owner_user_id?: number; status: string }[]>('/api/vendors/admin', token)
    .then((data) => {
  const gelenFirmalar: Firma[] = data.map((firma: {
    id: number
    company_name: string
    phone_number: string
    owner_user_id?: number
    status: string
  }) => ({
    id: firma.id,
    ad: firma.company_name,
    ownerId: firma.owner_user_id,
    telefon: firma.phone_number,
    durum: ({ draft: 'Taslak', pending: 'Beklemede', approved: 'Onaylandı', rejected: 'Reddedildi', suspended: 'Askıya Alındı', inactive: 'Pasif' } as Record<string, Firma['durum']>)[firma.status] ?? 'Bilinmiyor',
  }))

  if (!iptal) setFirmalar(gelenFirmalar)
})
    .catch((error) => {
      if (!iptal) setHata(error instanceof Error ? error.message : 'Firma verileri alınamadı.')
    })
  return () => { iptal = true }
}, [token])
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
    setHata(''); setIslem(id)
    await request(`/api/vendors/${id}/review`, token, 'PATCH', {
      status: apiDurum,
      review_note: apiDurum === 'approved' ? 'Firma başvurusu onaylandı.' : 'Firma başvurusu reddedildi.',
    })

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
    setHata(error instanceof Error ? error.message : 'Firma durumu güncellenemedi.')
  } finally { setIslem(null) }
}

  async function firmaDurumunuKaydet(event: FormEvent) {
    event.preventDefault()
    if (!seciliFirma || islem !== null || !gerekce.trim()) return
    const { id, durum } = seciliFirma
    if (durum !== 'Onaylandı' && durum !== 'Askıya Alındı') return
    const status = durum === 'Onaylandı' ? 'suspended' : 'approved'
    setIslem(id); setDurumHatasi(''); setDurumMesaji('')
    try {
      const result = await request<{ status: string }>(`/api/vendors/${id}/status`, token, 'PATCH', { status, reason: gerekce.trim() })
      const next = result.status === 'suspended' ? 'Askıya Alındı' : 'Onaylandı'
      setFirmalar(previous => previous.map(firma => firma.id === id ? { ...firma, durum: next } : firma))
      setSeciliFirma(previous => previous?.id === id ? { ...previous, durum: next } : previous)
      setDurumFormu(false); setGerekce(''); setDurumMesaji('Firma durumu kaydedildi.')
    } catch (error) {
      setDurumHatasi(error instanceof Error ? error.message : 'Firma durumu güncellenemedi.')
    } finally { setIslem(null) }
  }

  const owner = useAdminData<{ full_name: string }>(seciliFirma?.ownerId ? '/api/admin/users/' + seciliFirma.ownerId : null, token)
  const filtrelenmisFirmalar = firmalar.filter((firma) => {
    const aranan = arama.toLocaleLowerCase('tr-TR')

    const aramaUyuyor =
      firma.ad.toLocaleLowerCase('tr-TR').includes(aranan) ||
      firma.telefon.includes(aranan) || String(firma.ownerId ?? '').includes(aranan)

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
        Firma başvuruları yetkili yönetici hesabıyla değerlendirilir. Durum değişiklikleri kaydedilir.
      </p>

      {hata && <p role="alert">{hata}</p>}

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
          placeholder="Firma, telefon veya sahip numarası ara..."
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
          <option value="Askıya Alındı">Askıya Alındı</option>
        </select>
      </div>

      <div className="api-table">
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
                'Sahip No',
                'Telefon',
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
                <td style={{ padding: 12 }}>{firma.ownerId ? '#' + firma.ownerId : '—'}</td>
                <td style={{ padding: 12 }}>{firma.telefon}</td>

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
                      onClick={() => { setSeciliFirma(firma); setDurumFormu(false); setGerekce(''); setDurumHatasi(''); setDurumMesaji('') }}
                    >
                      Detay
                    </button>

                    {firma.durum === 'Beklemede' && (
                      <>
                        <button
                          disabled={islem !== null}
                          onClick={() =>
                            durumGuncelle(firma.id, 'Onaylandı')
                          }
                        >
                          Onayla
                        </button>

                        <button
                          disabled={islem !== null}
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
          onClick={() => { if (islem === null) setSeciliFirma(null) }}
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
              maxHeight: '90vh',
              overflowY: 'auto',
              boxShadow: '0 15px 40px rgba(0,0,0,0.15)',
            }}
          >
            <h2>Firma Detayları</h2>

            <p><strong>Firma:</strong> {seciliFirma.ad}</p>
            <p><strong>Firma sahibi:</strong> {owner.data?.full_name ?? (seciliFirma.ownerId ? '#' + seciliFirma.ownerId : '—')}</p>
            <LoadState {...owner} retry={owner.reload} />
            <p><strong>Telefon:</strong> {seciliFirma.telefon}</p>
            <p><strong>Durum:</strong> {seciliFirma.durum}</p>
            {durumMesaji && <p role="status">{durumMesaji}</p>}
            {(seciliFirma.durum === 'Onaylandı' || seciliFirma.durum === 'Askıya Alındı') && (
              durumFormu ? <form className="api-decision" onSubmit={firmaDurumunuKaydet}>
                <label>Gerekçe <textarea required maxLength={500} value={gerekce} disabled={islem !== null}
                  onChange={event => setGerekce(event.target.value)} /></label>
                {durumHatasi && <p role="alert">{durumHatasi}</p>}
                <div className="management-actions">
                  <button disabled={islem !== null || !gerekce.trim()}>Durumu Kaydet</button>
                  <button type="button" disabled={islem !== null} onClick={() => { setDurumFormu(false); setGerekce(''); setDurumHatasi('') }}>Vazgeç</button>
                </div>
              </form> : <button disabled={islem !== null} onClick={() => { setDurumFormu(true); setDurumMesaji('') }}>
                {seciliFirma.durum === 'Onaylandı' ? 'Firmayı Askıya Al' : 'Firmayı Yeniden Etkinleştir'}
              </button>
            )}


            <button
              onClick={() => { if (islem === null) setSeciliFirma(null) }}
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