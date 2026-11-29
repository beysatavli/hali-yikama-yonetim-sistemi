import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './pricingApi'
import FacilityWorkspace from './FacilityWorkspace'
import { financeMoney } from './financeFormatting'
import { useOperationsData } from './operationsApi'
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
  metrekare: number | null
  adresler: SiparisAdresi[]
  halilar: OrderItem[]
  tarih: string
  durum: SiparisDurumu
  not: string
}
type SiparisAdresi = {
  address_type: string; recipient_name: string; recipient_phone: string
  neighborhood?: string; address_line?: string; district_name?: string; city_name?: string
}
type OrderItem = { id: number; declared_name?: string; declared_sqm: number | null }
type SiparisTeklifi = { quote_type: string; decision: { decision: string; total_amount: number; currency: string } | null }
type Payment = { order_id: number; status: string; amount: string; currency: string }

type BackendSiparis = {
  id: number
  order_number: string
  customer_id: number
  vendor_id: number
  status: string
  customer_note: string | null
  created_at: string | null
  addresses?: SiparisAdresi[]
  items: OrderItem[]
}
const siparisiDonustur = (veri: BackendSiparis): Siparis => ({
  id: veri.id,
  siparisNo: veri.order_number,
  musteri: veri.addresses?.find((address) => address.address_type === 'pickup')?.recipient_name ?? `Müşteri #${veri.customer_id}`,
  telefon: veri.addresses?.find((address) => address.address_type === 'pickup')?.recipient_phone ?? '—',
  haliAdedi: veri.items?.length ?? 0,
  metrekare: veri.items?.length && veri.items.every(hali => hali.declared_sqm != null)
    ? veri.items.reduce((toplam, hali) => toplam + (hali.declared_sqm ?? 0), 0)
    : null,
  adresler: veri.addresses ?? [],
  halilar: veri.items ?? [],
  tarih: veri.created_at ?? '',
  durum: veri.status,
  not: veri.customer_note ?? '',
})
const durumlar = Object.keys(durumEtiketleri)

const facilityStages = new Set(['picked_up', 'at_facility', 'under_inspection', 'awaiting_price_approval', 'price_rejected', 'awaiting_payment'])
const otherWorkflows = new Set(['at_facility', 'under_inspection', 'washing', 'stain_treatment', 'washed', 'drying',
  'quality_control', 'rework', 'packaged', 'ready_for_delivery', 'return_scheduled', 'returning', 'returned', 'out_for_delivery', 'delivered'])
const paymentLabels: Record<string, string> = {
  verified: 'Doğrulandı', unverified: 'Doğrulanmadı', pending: 'Bekliyor', processing: 'İşleniyor', failed: 'Başarısız', cancelled: 'İptal edildi',
}

async function readPayment(token: string, vendorId: number, orderId: number) {
  let latest: Payment | undefined
  for (let offset = 0; ; offset += 25) {
    const query = new URLSearchParams({ q: '#' + orderId, offset: String(offset), limit: '25' })
    const page = await api<{ items: Payment[]; has_more: boolean }>(`/api/vendors/${vendorId}/finance/payments?${query}`, token)
    const attempts = page.items.filter(item => item.order_id === orderId)
    latest ??= attempts[0]
    const verified = attempts.find(item => item.status === 'verified')
    if (verified || !page.has_more) return verified ?? latest ?? null
  }
}

function SiparisOdemesi({ token, vendorId, id }: { token: string; vendorId: number; id: number }) {
  const payment = useOperationsData(useCallback(() => readPayment(token, vendorId, id), [token, vendorId, id]))
  if (payment.loading) return <p role="status">Ödeme kaydı sorgulanıyor...</p>
  if (payment.error) return <p role="alert">Ödeme bilgisi alınamadı. {payment.error}</p>
  return <p><strong>Ödeme:</strong> {payment.data
    ? `${paymentLabels[payment.data.status] ?? payment.data.status}${payment.data.status === 'verified' ? ' · ' + financeMoney(payment.data.amount, payment.data.currency) : ''}`
    : 'Ödeme kaydı bulunmuyor.'}</p>
}
const metrekareYaz = (alan: number | null) => alan == null ? '—' : `${alan.toLocaleString('tr-TR', { maximumFractionDigits: 6 })} m²`
const adresEtiketleri: Record<string, string> = { pickup: 'Alım adresi', delivery: 'Teslimat adresi' }
const tarihBicimi = new Intl.DateTimeFormat('tr-TR', { dateStyle: 'medium', timeStyle: 'short' })

function SiparisTutari({ token, id }: { token: string; id: number }) {
  const load = useCallback(() =>
    api<SiparisTeklifi[]>(`/api/quotes/order/${id}`, token)
      .then(teklifler => {
        if (!Array.isArray(teklifler)) throw new Error('Teklif verileri beklenen biçimde alınamadı.')
        return teklifler
      }), [token, id])
  const teklifler = useOperationsData(load)
  if (teklifler.loading) return <p role="status">Kabul edilen teklif kontrol ediliyor...</p>
  if (teklifler.error) return <p role="alert">Teklif tutarı alınamadı. {teklifler.error}</p>

  const karar = teklifler.data?.find(teklif =>
    teklif.quote_type === 'final' && teklif.decision?.decision === 'accepted'
  )?.decision
  return <p><strong>Kabul edilen teklif tutarı:</strong> {karar
    ? karar.total_amount.toLocaleString('tr-TR', { style: 'currency', currency: karar.currency })
    : 'Kabul edilmiş kesin teklif bulunmuyor.'}</p>
}

function SiparisYonetimi({ token, vendorId, roles }: SiparisYonetimiProps) {
  const [siparisler, setSiparisler] =
    useState<Siparis[]>([])

  const [tesisId, setTesisId] = useState<number | null>(null)
  const [arama, setArama] = useState('')
  const [filtre, setFiltre] = useState('Tümü')
  const [seciliSiparisId, setSeciliSiparisId] =
    useState<number | null>(null)
  const [hata, setHata] = useState('')
  const [revision, setRevision] = useState(0)
  const [yukleniyor, setYukleniyor] = useState(true)
  const detay = useRef<HTMLDialogElement>(null)
  const [guncellenenId, setGuncellenenId] = useState<number | null>(null)

  useEffect(() => {
    const controller = new AbortController()
    api<BackendSiparis[]>(`/api/orders/vendor/${vendorId}`, token, 'GET', undefined, controller.signal)
      .then((veriler) => {
        if (!controller.signal.aborted) setSiparisler(veriler.map(siparisiDonustur))
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) return
        setSiparisler([])
        setHata(error instanceof Error ? error.message : 'Siparişler alınamadı.')
      })
      .finally(() => { if (!controller.signal.aborted) setYukleniyor(false) })
    return () => controller.abort()
  }, [token, vendorId, revision])

  const seciliSiparis = siparisler.find((siparis) => siparis.id === seciliSiparisId)
  const detayAcik = Boolean(seciliSiparis)
  useEffect(() => {
    const dialog = detay.current
    if (detayAcik && dialog && !dialog.open) dialog.showModal()
  }, [detayAcik])
  const teklifYetkisi = roles.some(role => role === 'vendor_owner' || role === 'vendor_manager')
  const durumGecisleri = seciliSiparis ? durumSecenekleri(seciliSiparis.durum, roles).filter(status => !otherWorkflows.has(status)) : []

  const durumGuncelle = async (id: number, yeniDurum: SiparisDurumu) => {
    if (guncellenenId !== null) return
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

  const aranan = arama.trim()
  const arananTelefon = /^[+\d\s().-]+$/.test(aranan) ? aranan.replace(/\D/g, '') : ''
  const filtrelenmisSiparisler = siparisler.filter((siparis) => {
    const eslesiyor =
      siparis.musteri.toLocaleLowerCase('tr-TR').includes(aranan.toLocaleLowerCase('tr-TR')) ||
      siparis.id.toString().includes(aranan) ||
      siparis.siparisNo.toLowerCase().includes(aranan.toLowerCase()) ||
      (arananTelefon !== '' && siparis.telefon.replace(/\D/g, '').includes(arananTelefon))

    return eslesiyor &&
      (filtre === 'Tümü' || siparis.durum === filtre)
  })

  if (tesisId !== null) return <FacilityWorkspace orderId={tesisId} token={token} vendorId={vendorId} roles={roles} onBack={() => {
    setTesisId(null); setHata(''); setYukleniyor(true); setRevision(value => value + 1)
  }} />

  return (
    <section className="content-card">
      <h2>Sipariş Yönetimi</h2>

      <p>
        Firmanıza gelen siparişleri görüntüleyebilir,
        detaylarını inceleyebilir ve süreçlerini takip edebilirsiniz.
      </p>

      {hata && !seciliSiparis && <p role="alert">{hata}</p>}
      <button disabled={yukleniyor || guncellenenId !== null} onClick={() => { setYukleniyor(true); setHata(''); setSeciliSiparisId(null); setRevision(value => value + 1) }}>Verileri Yenile</button>
      {yukleniyor && <p role="status">Siparişler yükleniyor...</p>}

      <div style={{
        display: 'flex',
        gap: 12,
        flexWrap: 'wrap',
        marginBottom: 24,
      }}>
        <input
          type="search"
          aria-label="Sipariş ara"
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
          aria-label="Duruma göre filtrele"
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
                <td style={{ padding: 12 }}>{metrekareYaz(siparis.metrekare)}</td>
                <td style={{ padding: 12 }}>
                  {teklifYetkisi ? 'Detayda' : '—'}
                </td>
                <td style={{ padding: 12 }}>{durumEtiketi(siparis.durum)}</td>
                <td style={{ padding: 12 }}>{teklifYetkisi ? 'Detayda' : '—'}</td>
                <td style={{ padding: 12 }}>
                  <button
                    type="button"
                    disabled={yukleniyor}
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
            {aranan || filtre !== 'Tümü' ? 'Aramanıza uygun sipariş bulunamadı.' : 'Sipariş bulunamadı.'}
          </p>
        )}
      </div>

      {seciliSiparis && (
        <dialog
          className="siparis-detay"
          ref={detay}
          onClose={() => setSeciliSiparisId(null)}
          aria-label="Sipariş Detayları"
          style={{
            width: 'calc(100% - 40px)',
            maxWidth: 560,
            maxHeight: '85vh',
            overflowY: 'auto',
            background: 'white',
            color: '#0f172a',
            border: 0,
            borderRadius: 14,
            padding: 28,
          }}
        >
          <h2>Sipariş {seciliSiparis.siparisNo}</h2>
          {hata && <p role="alert">{hata}</p>}

          <p><strong>Müşteri:</strong> {seciliSiparis.musteri}</p>
          <p><strong>Telefon:</strong> {seciliSiparis.telefon}</p>
          <p><strong>Halı Adedi:</strong> {seciliSiparis.haliAdedi}</p>
          <p><strong>Beyan edilen toplam alan:</strong> {metrekareYaz(seciliSiparis.metrekare)}</p>
          <p><strong>Sipariş tarihi:</strong> {seciliSiparis.tarih ? tarihBicimi.format(new Date(seciliSiparis.tarih)) : '—'}</p>
          {teklifYetkisi
            ? <SiparisTutari key={seciliSiparis.id} token={token} id={seciliSiparis.id} />
            : <p><strong>Kabul edilen teklif tutarı:</strong> Bu rol için erişilemiyor.</p>}
          {teklifYetkisi ? <SiparisOdemesi token={token} vendorId={vendorId} id={seciliSiparis.id} />
            : <p><strong>Ödeme:</strong> Bu rol için erişilemiyor.</p>}
          <p><strong>Not:</strong> {seciliSiparis.not || 'Yok'}</p>

          {seciliSiparis.halilar.length > 0 && <>
            <h3>Halılar</h3>
            <ul>
              {seciliSiparis.halilar.map(hali => <li key={hali.id}>
                {hali.declared_name || `Halı kalemi #${hali.id}`} · {metrekareYaz(hali.declared_sqm)}
              </li>)}
            </ul>
          </>}
          {seciliSiparis.adresler.map(adres => <p key={adres.address_type}>
            <strong>{adresEtiketleri[adres.address_type] ?? adres.address_type}:</strong>{' '}
            {[adres.neighborhood, adres.address_line, adres.district_name, adres.city_name].filter(Boolean).join(', ') || '—'}
          </p>)}

          {facilityStages.has(seciliSiparis.durum) && <p>
            <button type="button" disabled={guncellenenId !== null} onClick={() => {
              detay.current?.close(); setSeciliSiparisId(null); setTesisId(seciliSiparis.id)
            }}>Tesis işlemlerini aç</button>
          </p>}

          <label htmlFor="siparis-durum">
            <strong>Sipariş Durumu</strong>
          </label>

          <select
            id="siparis-durum"
            value={seciliSiparis.durum}
            disabled={guncellenenId !== null || durumGecisleri.length === 0}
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
            {durumGecisleri.map((durum) => (
              <option key={durum} value={durum}>{durumEtiketi(durum)}</option>
            ))}
          </select>

          <button
            type="button"
            onClick={() => { detay.current?.close(); setSeciliSiparisId(null) }}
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
        </dialog>
      )}
    </section>
  )
}

export default SiparisYonetimi
