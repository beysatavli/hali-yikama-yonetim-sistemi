import { useState, type FormEvent } from 'react'
import { LoadState, PageNav } from './AdminListControls'
import { dateTime, money, pageSize, useAdminAction, useAdminData } from './adminData'
import { request } from './api'

type Status = 'draft' | 'active' | 'paused' | 'ended'
type CampaignType = 'discount' | 'featured_vendor'
type DiscountType = 'percentage' | 'fixed_amount'
type CampaignWrite = {
  campaign_type: CampaignType; name: string; description: string | null; campaign_code: string | null
  discount_type: DiscountType | null; discount_value: string | null; minimum_order_amount: string
  maximum_discount_amount: string | null; starts_at: string; ends_at: string; maximum_redemptions: number | null
}
type Campaign = CampaignWrite & { id: number; vendor_id: number | null; status: Status }
type Vendor = { id: number; company_name: string; status: string }

const path = '/api/admin/campaigns'
const typeLabels = { discount: 'İndirim', featured_vendor: 'Firma öne çıkarma' }
const statusLabels: Record<Status, string> = { draft: 'Taslak', active: 'Etkin', paused: 'Duraklatıldı', ended: 'Sonlandırıldı' }

function inputDate(value?: string) {
  if (!value) return ''
  const time = new Date(value)
  return new Date(time.getTime() - time.getTimezoneOffset() * 60000).toISOString().slice(0, 19)
}

function writeDate(value: Date, original?: string) {
  return original && value.getTime() === new Date(inputDate(original)).getTime() ? original : value.toISOString()
}

function CampaignForm({ campaign, vendors, busy, save, close }: {
  campaign: Campaign | null; vendors: Vendor[]; busy: boolean
  save: (body: CampaignWrite, vendorId: number | null) => void; close: () => void
}) {
  const [campaignType, setType] = useState<CampaignType>(campaign?.campaign_type ?? 'discount')
  const [discountType, setDiscount] = useState<DiscountType>(campaign?.discount_type ?? 'percentage')
  const [vendor, setVendor] = useState(campaign?.vendor_id?.toString() ?? '')
  const [error, setError] = useState('')
  const isDiscount = campaignType === 'discount'
  const requiresVendor = campaignType === 'featured_vendor'

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    const value = (key: string) => String(values.get(key) ?? '').trim()
    const starts = new Date(value('starts_at'))
    const ends = new Date(value('ends_at'))
    if (!(starts.getTime() < ends.getTime())) {
      setError('Kampanya bitişi başlangıcından sonra olmalıdır.')
      return
    }
    setError('')
    save({
      campaign_type: campaignType, name: value('name'), description: value('description') || null,
      campaign_code: value('campaign_code') || null,
      discount_type: isDiscount ? discountType : null, discount_value: isDiscount ? value('discount_value') : null,
      minimum_order_amount: value('minimum_order_amount') || '0',
      maximum_discount_amount: isDiscount && discountType === 'percentage' ? value('maximum_discount_amount') || null : null,
      starts_at: writeDate(starts, campaign?.starts_at), ends_at: writeDate(ends, campaign?.ends_at),
      maximum_redemptions: value('maximum_redemptions') ? Number(value('maximum_redemptions')) : null,
    }, vendor ? Number(vendor) : null)
  }

  return <form className="api-decision admin-management-form" aria-label={campaign ? 'Kampanya düzenleme' : 'Kampanya oluşturma'} onSubmit={submit}>
    <h3>{campaign ? 'Kampanyayı düzenle' : 'Yeni kampanya'}</h3>
    <fieldset disabled={busy}>
      <label>Kampanya adı<input name="name" required maxLength={120} defaultValue={campaign?.name} /></label>
      <label>Tür<select value={campaignType} onChange={(event) => setType(event.target.value as CampaignType)}>
        <option value="discount">İndirim</option>
        {(vendor || !campaign) && <option value="featured_vendor">Firma öne çıkarma</option>}
      </select></label>
      {campaign ? <p>{vendors.find((item) => item.id === campaign.vendor_id)?.company_name ??
        (campaign.vendor_id ? 'Firma #' + campaign.vendor_id : 'Platform geneli')}</p> :
        <label>Firma<select required={requiresVendor} value={vendor} onChange={(event) => setVendor(event.target.value)}>
          <option value="">{requiresVendor ? 'Firma seçin' : 'Platform geneli'}</option>
          {vendors.filter((item) => item.status === 'approved').map((item) =>
            <option key={item.id} value={item.id}>{item.company_name}</option>)}
        </select></label>}
      <label>Açıklama<textarea name="description" maxLength={2000} defaultValue={campaign?.description ?? ''} /></label>
      <label>Kampanya kodu<input name="campaign_code" minLength={3} maxLength={40} defaultValue={campaign?.campaign_code ?? ''} /></label>
      {isDiscount && <>
        <label>İndirim türü<select value={discountType} onChange={(event) => setDiscount(event.target.value as DiscountType)}>
          <option value="percentage">Yüzde</option><option value="fixed_amount">Sabit tutar</option>
        </select></label>
        <label>İndirim değeri<input name="discount_value" type="number" required min="0.01"
          max={discountType === 'percentage' ? '100' : '9999999999.99'} step="0.01" defaultValue={campaign?.discount_value ?? ''} /></label>
        {discountType === 'percentage' && <label>Azami indirim (₺)<input name="maximum_discount_amount" type="number"
          min="0.01" max="9999999999.99" step="0.01" defaultValue={campaign?.maximum_discount_amount ?? ''} /></label>}
      </>}
      <label>Asgari sipariş tutarı (₺)<input name="minimum_order_amount" type="number" min="0"
        max="9999999999.99" step="0.01" defaultValue={campaign?.minimum_order_amount ?? '0'} /></label>
      <label>Kullanım sınırı<input name="maximum_redemptions" type="number" min="1"
        max="2147483647" step="1" defaultValue={campaign?.maximum_redemptions ?? ''} /></label>
      <label>Başlangıç (cihaz saati)<input name="starts_at" type="datetime-local" step="1" required defaultValue={inputDate(campaign?.starts_at)} /></label>
      <label>Bitiş (cihaz saati)<input name="ends_at" type="datetime-local" step="1" required defaultValue={inputDate(campaign?.ends_at)} /></label>
      <div className="api-controls">
        <button type="submit">{campaign ? 'Değişiklikleri kaydet' : 'Taslak kampanya oluştur'}</button>
        <button type="button" onClick={close}>Vazgeç</button>
      </div>
    </fieldset>
    {error && <p role="alert">{error}</p>}
  </form>
}

export default function CampaignManagement({ token }: { token: string }) {
  const [offset, setOffset] = useState(0)
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [status, setStatus] = useState('')
  const [form, setForm] = useState<Campaign | null>()
  const [ending, setEnding] = useState<number | null>(null)
  const filters = new URLSearchParams({ offset: String(offset), limit: String(pageSize + 1) })
  if (query) filters.set('q', query)
  if (status) filters.set('status', status)
  const records = useAdminData<Campaign[]>(path + '?' + filters, token)
  const vendors = useAdminData<Vendor[]>('/api/vendors/admin', token)
  const action = useAdminAction()

  function changeStatus(campaign: Campaign, next: Status) {
    void action.run(async () => {
      await request(path + '/' + campaign.id + '/status', token, 'PATCH', { status: next })
      setEnding(null)
      records.reload()
    }, 'Kampanya durumu güncellendi.')
  }

  return <>
    <form className="api-controls" onSubmit={(event) => { event.preventDefault(); setQuery(search.trim()); setOffset(0) }}>
      <label>Kampanya adı, kodu veya açıklaması<input value={search} maxLength={100} onChange={(event) => setSearch(event.target.value)} /></label>
      <label>Kampanya durumu<select value={status} onChange={(event) => { setStatus(event.target.value); setOffset(0) }}>
        <option value="">Tümü</option>
        {Object.entries(statusLabels).map(([code, label]) => <option key={code} value={code}>{label}</option>)}
      </select></label>
      <button type="submit">Ara</button>
      <button type="button" disabled={action.busy || !vendors.data} onClick={() => { action.reset(); setForm(null) }}>Yeni kampanya</button>
    </form>
    <LoadState {...vendors} retry={vendors.reload} />
    <LoadState {...records} retry={records.reload} />
    {action.error && <p role="alert">{action.error}</p>}
    {action.notice && <p role="status">{action.notice}</p>}
    {form !== undefined && <CampaignForm key={form?.id ?? 'new'} campaign={form}
      vendors={vendors.data ?? []} busy={action.busy} close={() => { setForm(undefined); action.reset() }}
      save={(body, vendor_id) => void action.run(async () => {
        await request(form ? path + '/' + form.id : path, token, form ? 'PUT' : 'POST', form ? body : { ...body, vendor_id })
        setForm(undefined)
        if (!form) { setOffset(0); setStatus(''); setQuery(''); setSearch('') }
        records.reload()
      }, form ? 'Kampanya düzenlendi.' : 'Kampanya taslağı oluşturuldu.')} />}
    {records.data && <>
      {records.data.length === 0 ? <p>Kampanya bulunamadı.</p> : <div className="api-table"><table aria-label="Kampanyalar">
        <thead><tr>{['Kampanya', 'Kapsam', 'İndirim', 'Geçerlilik', 'Durum', 'İşlem'].map((label) =>
          <th scope="col" key={label}>{label}</th>)}</tr></thead>
        <tbody>{records.data.slice(0, pageSize).map((item) => <tr key={item.id}>
          <th scope="row">{item.name}{item.campaign_code && <small>{item.campaign_code}</small>}</th>
          <td>{typeLabels[item.campaign_type]} · {item.vendor_id === null ? 'Platform geneli' :
            vendors.data?.find((vendor) => vendor.id === item.vendor_id)?.company_name ?? 'Firma #' + item.vendor_id}</td>
          <td>{item.discount_type === 'percentage' ? '%' + Number(item.discount_value).toLocaleString('tr-TR') : money(item.discount_value)}</td>
          <td>{dateTime(item.starts_at)}<br />{dateTime(item.ends_at)}</td>
          <td>{statusLabels[item.status]}</td>
          <td><div className="management-actions">
            {item.status === 'draft' && <button disabled={action.busy} onClick={() => { action.reset(); setForm(item) }}>Düzenle</button>}
            {(item.status === 'draft' || item.status === 'paused') && <button disabled={action.busy}
              onClick={() => changeStatus(item, 'active')}>Etkinleştir</button>}
            {item.status === 'active' && <button disabled={action.busy} onClick={() => changeStatus(item, 'paused')}>Duraklat</button>}
            {item.status !== 'ended' && (ending === item.id ? <>
              <button disabled={action.busy} onClick={() => changeStatus(item, 'ended')}>Sonlandırmayı onayla</button>
              <button disabled={action.busy} onClick={() => setEnding(null)}>Vazgeç</button>
            </> : <button disabled={action.busy} onClick={() => setEnding(item.id)}>Sonlandır</button>)}
          </div></td>
        </tr>)}</tbody>
      </table></div>}
      <PageNav offset={offset} more={records.data.length > pageSize} onChange={setOffset} />
    </>}
  </>
}
