import { useState } from 'react'
import { LoadState, PageNav } from './AdminListControls'
import { dateTime, orderLabels, pagePath, useAdminData, type Page } from './adminData'

type OrderEvent = { event_id: number; reference_id: number; kind: string; status: string; occurred_at: string; order_item_id?: number | null
  details?: { model_name?: string; model_version?: string; result?: {
    image_usable: boolean; findings: { kind: 'stain' | 'damage'; label: string; confidence: number }[]
  } | null } | null
}

function Analysis({ event }: { event: OrderEvent }) {
  const details = event.details
  const result = details?.result
  return <div>
    <p>Fotoğraf #{event.reference_id}{event.order_item_id != null && ` · Halı #${event.order_item_id}`}
      {details?.model_name && ` · Model ${details.model_name}`}{details?.model_version && ` ${details.model_version}`}</p>
    {event.status !== 'succeeded' ? <p>Analiz başarısız.</p> : !result ? <p>Doğrulanmış analiz sonucu bulunmuyor.</p>
      : !result.image_usable ? <p>Fotoğraf analiz için uygun bulunmadı.</p>
      : result.findings.length === 0 ? <p>Bulgu kaydedilmedi.</p>
      : <ul>{result.findings.map((finding, index) => <li key={index}>
        {finding.kind === 'stain' ? 'Leke' : 'Hasar'} · {finding.label} · Güven {finding.confidence.toLocaleString('tr-TR', { style: 'percent', maximumFractionDigits: 1 })}
      </li>)}</ul>}
  </div>
}

const eventLabels: Record<string, string> = {
  order: 'Sipariş', order_status: 'Sipariş durumu', inspection: 'Fiziksel kontrol', photo: 'Fotoğraf',
  stain: 'Leke', damage: 'Hasar', quote: 'Teklif', decision: 'Teklif kararı', payment: 'Ödeme',
  payment_status: 'Ödeme durumu', refund_status: 'İade durumu', transport: 'Taşıma', quality: 'Kalite kontrol',
  ai_analysis: 'Fotoğraf analizi', delivery_proof: 'Teslim kanıtı', complaint: 'Şikâyet', complaint_status: 'Şikâyet durumu',
}
const eventStatuses: Record<string, string> = {
  ...orderLabels, pending: 'Bekliyor', processing: 'İşleniyor', failed: 'Başarısız', cancelled: 'İptal edildi', succeeded: 'Başarılı', assigned: 'Atandı', in_progress: 'Devam ediyor',
  completed: 'Tamamlandı', approved: 'Onaylandı', accepted: 'Kabul edildi', rejected: 'Reddedildi',
  sent: 'Gönderildi', draft: 'Taslak', passed: 'Geçti', rework_required: 'Yeniden işlem gerekli',
}

export default function OrderHistory({ token, id }: { token: string; id: number }) {
  const [offset, setOffset] = useState(0)
  const history = useAdminData<Page<OrderEvent>>(pagePath('/api/admin/orders/' + id + '/timeline', offset), token)
  return <>
    <h4>İşlem Geçmişi</h4>
    <LoadState {...history} retry={history.reload} />
    {history.data && <>
      {history.data.items.length === 0 ? <p>İşlem kaydı bulunamadı.</p> : (
        <ul>{history.data.items.map((event) => <li key={event.kind + '-' + event.event_id}>
          <time dateTime={event.occurred_at}>{dateTime(event.occurred_at)}</time>
          {' · '}{eventLabels[event.kind] ?? event.kind}{' · '}{eventStatuses[event.status] ?? event.status}
          {event.kind === 'ai_analysis' && <Analysis event={event} />}
        </li>)}</ul>
      )}
      <PageNav offset={offset} more={history.data.has_more} onChange={setOffset} />
    </>}
  </>
}
