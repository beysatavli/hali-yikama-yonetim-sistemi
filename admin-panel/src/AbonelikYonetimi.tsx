import { useState, type FormEvent } from 'react'
import { LoadState, PageNav } from './AdminListControls'
import { dateTime, money, pagePath, useAdminAction, useAdminData, type Page } from './adminData'
import { request } from './api'

type PlanWrite = {
  plan_code: string
  name: string
  description: string | null
  monthly_price: string | null
  annual_price: string | null
  trial_days: number
  max_staff_count: number | null
  max_monthly_orders: number | null
  sponsored_listing: boolean
}
type Plan = PlanWrite & { id: number; is_active: boolean }
type Subscription = {
  id: number; vendor_id: number; plan_name_snapshot: string; status: string
  billing_interval: 'monthly' | 'annual'; amount_per_period: string; currency: string
  current_period_ends_at: string; cancel_at_period_end: boolean
}
type Vendor = { id: number; company_name: string }

const plansPath = '/api/admin/subscription-plans'
const subscriptionsPath = '/api/admin/vendor-subscriptions'
const statuses = {
  trialing: 'Deneme', active: 'Aktif', past_due: 'Ödeme bekliyor', cancelled: 'İptal edildi', expired: 'Süresi doldu',
}
const limitLabel = (value: number | null) => value === null ? 'Sınırsız' : value

function PlanForm({ plan, busy, onSave, onClose }: {
  plan: Plan | null; busy: boolean; onSave: (body: PlanWrite) => void; onClose: () => void
}) {
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const value = (name: string) => String(fields.get(name) ?? '').trim()
    const optionalNumber = (name: string) => value(name) ? Number(value(name)) : null
    onSave({
      plan_code: value('plan_code'), name: value('name'), description: value('description') || null,
      monthly_price: value('monthly_price') || null, annual_price: value('annual_price') || null,
      trial_days: Number(value('trial_days')), max_staff_count: optionalNumber('max_staff_count'),
      max_monthly_orders: optionalNumber('max_monthly_orders'), sponsored_listing: fields.has('sponsored_listing'),
    })
  }

  return <form className="api-decision admin-management-form" onSubmit={submit}>
    <h3>{plan ? 'Paketi düzenle' : 'Yeni paket'}</h3>
    <fieldset disabled={busy}>
      <label>Paket kodu<input name="plan_code" list="standard-package-codes" required minLength={2} maxLength={40} defaultValue={plan?.plan_code} /></label>
      <datalist id="standard-package-codes"><option value="basic" /><option value="pro" /><option value="enterprise" /></datalist>
      <label>Paket adı<input name="name" required maxLength={100} defaultValue={plan?.name} /></label>
      <label>Açıklama<textarea name="description" maxLength={2000} defaultValue={plan?.description ?? ''} /></label>
      <label>Aylık ücret (TL)<input name="monthly_price" type="number" min="0" max="9999999999.99" step="0.01" defaultValue={plan?.monthly_price ?? ''} /></label>
      <label>Yıllık ücret (TL)<input name="annual_price" type="number" min="0" max="9999999999.99" step="0.01" defaultValue={plan?.annual_price ?? ''} /></label>
      <p>En az bir ücret girin. Ücretsiz dönem için 0 yazın.</p>
      <label>Deneme günü<input name="trial_days" type="number" required min="0" max="32767" defaultValue={plan?.trial_days ?? 0} /></label>
      <label>Aktif personel limiti<input name="max_staff_count" type="number" min="1" max="2147483647" defaultValue={plan?.max_staff_count ?? ''} /></label>
      <label>Aylık sipariş limiti<input name="max_monthly_orders" type="number" min="1" max="2147483647" defaultValue={plan?.max_monthly_orders ?? ''} /></label>
      <p>Boş bırakılan limit sınırsızdır.</p>
      <label><span><input name="sponsored_listing" type="checkbox" defaultChecked={plan?.sponsored_listing} /> Firmayı sponsorlu göster</span></label>
      <div className="api-controls"><button type="submit">Kaydet</button><button type="button" onClick={onClose}>Vazgeç</button></div>
    </fieldset>
  </form>
}

function Plans({ token }: { token: string }) {
  const [offset, setOffset] = useState(0)
  const [editor, setEditor] = useState<Plan | 'new' | null>(null)
  const plans = useAdminData<Page<Plan>>(pagePath(plansPath, offset), token)
  const action = useAdminAction()

  function save(body: PlanWrite) {
    void action.run(async () => {
      const editing = editor && editor !== 'new' ? editor : null
      await request(editing ? plansPath + '/' + editing.id : plansPath, token, editing ? 'PUT' : 'POST', body)
      setEditor(null)
      if (!editing) setOffset(0)
      plans.reload()
    }, 'Paket kaydedildi.')
  }

  return <>
    {action.error && <p role="alert">{action.error}</p>}
    {action.notice && <p role="status">{action.notice}</p>}
    {editor === null ? <button onClick={() => { action.reset(); setEditor('new') }}>Yeni paket</button> :
      <PlanForm key={editor === 'new' ? 'new' : editor.id} plan={editor === 'new' ? null : editor} busy={action.busy}
        onSave={save} onClose={() => { action.reset(); setEditor(null) }} />}
    <LoadState {...plans} retry={plans.reload} />
    {plans.data && <>
      {plans.data.items.length ? <div className="api-table"><table>
        <thead><tr><th>Paket</th><th>Aylık / yıllık</th><th>Deneme</th><th>Personel / sipariş</th><th>Sponsorlu</th><th>Durum</th><th>İşlem</th></tr></thead>
        <tbody>{plans.data.items.map(plan => <tr key={plan.id}>
          <th scope="row">{plan.name}</th><td>{money(plan.monthly_price)} / {money(plan.annual_price)}</td><td>{plan.trial_days} gün</td>
          <td>{limitLabel(plan.max_staff_count)} / {limitLabel(plan.max_monthly_orders)}</td><td>{plan.sponsored_listing ? 'Evet' : 'Hayır'}</td>
          <td>{plan.is_active ? 'Aktif' : 'Pasif'}</td>
          <td><div className="api-controls">
            <button disabled={action.busy} onClick={() => { action.reset(); setEditor(plan) }}>Düzenle</button>
            <button disabled={action.busy} onClick={() => void action.run(async () => {
              await request(plansPath + '/' + plan.id + '/status', token, 'PATCH', { is_active: !plan.is_active })
              plans.reload()
            }, 'Paket durumu güncellendi.')}>{plan.is_active ? 'Pasife al' : 'Etkinleştir'}</button>
          </div></td>
        </tr>)}</tbody>
      </table></div> : <p>Abonelik paketi bulunamadı.</p>}
      <PageNav offset={offset} more={plans.data.has_more} onChange={setOffset} />
    </>}
  </>
}

function Subscriptions({ token }: { token: string }) {
  const [offset, setOffset] = useState(0)
  const [vendor, setVendor] = useState('')
  const [status, setStatus] = useState('')
  const vendors = useAdminData<Vendor[]>('/api/vendors/admin', token)
  const subscriptions = useAdminData<Page<Subscription>>(pagePath(subscriptionsPath, offset, { vendor_id: vendor, status }), token)
  return <>
    <div className="api-controls">
      <label>Firma<select value={vendor} onChange={e => { setVendor(e.target.value); setOffset(0) }}><option value="">Tümü</option>
        {vendors.data?.map(row => <option key={row.id} value={row.id}>{row.company_name}</option>)}</select></label>
      <label>Durum<select value={status} onChange={e => { setStatus(e.target.value); setOffset(0) }}><option value="">Tümü</option>
        {Object.entries(statuses).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
    </div>
    <LoadState {...subscriptions} retry={subscriptions.reload} />
    {subscriptions.data && <>
      {subscriptions.data.items.length ? <div className="api-table"><table>
        <thead><tr><th>Firma</th><th>Paket</th><th>Dönem ücreti</th><th>Durum</th><th>Dönem sonu</th></tr></thead>
        <tbody>{subscriptions.data.items.map(row => <tr key={row.id}>
          <th scope="row">{vendors.data?.find(v => v.id === row.vendor_id)?.company_name ?? 'Firma #' + row.vendor_id}</th>
          <td>{row.plan_name_snapshot}</td><td>{money(row.amount_per_period, row.currency)} · {row.billing_interval === 'monthly' ? 'Aylık' : 'Yıllık'}</td>
          <td>{statuses[row.status as keyof typeof statuses] ?? row.status}{row.cancel_at_period_end && ' · Dönem sonunda iptal'}</td>
          <td>{dateTime(row.current_period_ends_at)}</td>
        </tr>)}</tbody>
      </table></div> : <p>Abonelik bulunamadı.</p>}
      <PageNav offset={offset} more={subscriptions.data.has_more} onChange={setOffset} />
    </>}
  </>
}

export default function AbonelikYonetimi({ token }: { token: string }) {
  const [history, setHistory] = useState(false)
  return <section className="content-card">
    <nav className="api-controls finance-tabs" aria-label="Abonelik bölümleri">
      <button aria-pressed={!history} onClick={() => setHistory(false)}>Paketler</button>
      <button aria-pressed={history} onClick={() => setHistory(true)}>Firma abonelikleri</button>
    </nav>
    {history ? <Subscriptions token={token} /> : <Plans token={token} />}
  </section>
}
