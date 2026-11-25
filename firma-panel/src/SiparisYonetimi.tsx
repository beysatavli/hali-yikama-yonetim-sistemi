import { useEffect, useState } from 'react'
import { api } from './pricingApi'
import { durumEtiketleri, durumEtiketi, durumSecenekleri } from './orderStatus'
type SiparisYonetimiProps = {
  token: string
  vendorId: number
  roles: string[]
}

type SiparisDurumu = string

type Siparis = {
  id: number
  siparisNo: string
  musteri: string
  telefon: string
  haliAdedi: number
  metrekare: number
  tutar: number | null
  tarih: string
  durum: SiparisDurumu
  odeme: string
  not: string
}
type BackendSiparis = {
  id: number
  order_number: string
  customer_id: number
  vendor_id: number
  status: string
  customer_note: string | null
  created_at: string | null
  addresses?: { address_type: string; recipient_name: string; recipient_phone: string }[]
  items: {
    id: number
    declared_sqm: number | null
  }[]
}
const siparisiDonustur = (veri: BackendSiparis): Siparis => ({
  id: veri.id,
  siparisNo: veri.order_number,
  musteri: veri.addresses?.find((address) => address.address_type === 'pickup')?.recipient_name ?? `Müşteri #${veri.customer_id}`,
  telefon: veri.addresses?.find((address) => address.address_type === 'pickup')?.recipient_phone ?? '—',
  haliAdedi: veri.items?.length ?? 0,
  metrekare: veri.items?.reduce(
    (toplam, hali) => toplam + (hali.declared_sqm ?? 0),
    0
  ) ?? 0,
  tutar: null,
  tarih: veri.created_at ?? '',
  durum: veri.status,
  odeme: 'Ödeme kaydı doğrulanmadı',
  not: veri.customer_note ?? '',
})
const durumlar = Object.keys(durumEtiketleri)

const paraYaz = (tutar: number | null) => tutar === null ? '—' :
  tutar.toLocaleString('tr-TR', { style: 'currency', currency: 'TRY' })

function SiparisYonetimi({ token, vendorId, roles }: SiparisYonetimiProps) {
  const [siparisler, setSiparisler] =
    useState<Siparis[]>([])

  const [arama, setArama] = useState('')
  const [filtre, setFiltre] = useState('Tümü')
  const [seciliSiparisId, setSeciliSiparisId] =
    useState<number | null>(null)
  const [hata, setHata] = useState('')
  const [yukleniyor, setYukleniyor] = useState(true)
  const [guncellenenId, setGuncellenenId] = useState<number | null>(null)

  useEffect(() => {
    let iptal = false
    api<BackendSiparis[]>(`/api/orders/vendor/${vendorId}`, token)
      .then((veriler) => {
        if (!iptal) setSiparisler(veriler.map(siparisiDonustur))
      })
      .catch((error: unknown) => {
        if (!iptal) setHata(error instanceof Error ? error.message : 'Siparişler alınamadı.')
      })
      .finally(() => { if (!iptal) setYukleniyor(false) })
    return () => { iptal = true }
  }, [token, vendorId])

  const seciliSiparis = siparisler.find((siparis) => siparis.id === seciliSiparisId)

  const durumGuncelle = async (id: number, yeniDurum: SiparisDurumu) => {
    setHata('')
    setGuncellenenId(id)
    try {
      const veri = await api<BackendSiparis>(
        `/api/orders/${id}/status?new_status=${encodeURIComponent(yeniDurum)}`, token, 'PATCH'
      )
      setSiparisler((onceki) => onceki.map((siparis) => siparis.id === id ? siparisiDonustur(veri) : siparis))
    } catch (error) {
      setHata(error instanceof Error ? error.message : 'Sipariş durumu güncellenemedi.')
    } finally {
      setGuncellenenId(null)
    }
  }

  const filtrelenmisSiparisler = siparisler.filter((siparis) => {
    const aranan = arama.toLocaleLowerCase('tr-TR')

    const eslesiyor =
      siparis.musteri.toLocaleLowerCase('tr-TR').includes(aranan) ||
      siparis.id.toString().includes(aranan) ||
      siparis.siparisNo.toLocaleLowerCase('tr-TR').includes(aranan) ||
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
        Siparişler seçili firmanın kayıtlarından alınır. Tutar ve ödeme bilgisi,
        ilgili kayıtlar doğrulanana kadar gösterilmez.
      </p>

      {hata && <p role="alert">{hata}</p>}
      {yukleniyor && <p role="status">Siparişler yükleniyor...</p>}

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
              {durumEtiketi(durum)}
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
                <td style={{ padding: 12 }}>{siparis.siparisNo}</td>
                <td style={{ padding: 12 }}>{siparis.musteri}</td>
                <td style={{ padding: 12 }}>{siparis.haliAdedi}</td>
                <td style={{ padding: 12 }}>{siparis.metrekare} m²</td>
                <td style={{ padding: 12 }}>
                  {paraYaz(siparis.tutar)}
                </td>
                <td style={{ padding: 12 }}>{durumEtiketi(siparis.durum)}</td>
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

        {!yukleniyor && !hata && filtrelenmisSiparisler.length === 0 && (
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
            <h2>Sipariş {seciliSiparis.siparisNo}</h2>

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
              disabled={guncellenenId !== null || durumSecenekleri(seciliSiparis.durum, roles).length === 0}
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
              <option value={seciliSiparis.durum}>{durumEtiketi(seciliSiparis.durum)}</option>
              {durumSecenekleri(seciliSiparis.durum, roles).map((durum) => (
                <option key={durum} value={durum}>{durumEtiketi(durum)}</option>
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