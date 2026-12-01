import { useState, type FormEvent } from 'react'
import { request } from './api'
import { LoadState } from './AdminListControls'
import { useAdminAction, useAdminData } from './adminData'

type Settings = {
  platform_name: string
  support_email: string
  support_phone: string
  maintenance_mode: boolean
  minimum_order_amount: string | number
}

function SettingsForm({ initial, token }: { initial: Settings; token: string }) {
  const [saved, setSaved] = useState(initial)
  const [draft, setDraft] = useState({ ...initial, minimum_order_amount: String(initial.minimum_order_amount) })
  const action = useAdminAction()
  const money = draft.minimum_order_amount.trim().replace(',', '.')
  const changes: Partial<Settings> = {}
  const fields = ['platform_name', 'support_email', 'support_phone'] as const
  for (const key of fields) if (draft[key].trim() !== saved[key]) changes[key] = draft[key].trim()
  if (draft.maintenance_mode !== saved.maintenance_mode) changes.maintenance_mode = draft.maintenance_mode
  if (money === '' || Number(money) !== Number(saved.minimum_order_amount)) changes.minimum_order_amount = money
  const validMoney = /^\d{1,10}(\.\d{1,2})?$/.test(money)
  function submit(event: FormEvent) {
    event.preventDefault()
    if (!validMoney || !Object.keys(changes).length) return
    void action.run(async () => {
      const result = await request<Settings>('/api/admin/system-parameters/effective/platform', token, 'PATCH', changes)
      setSaved(result)
      setDraft({ ...result, minimum_order_amount: String(result.minimum_order_amount) })
    }, 'Platform ayarları kaydedildi.')
  }
  const labels = { platform_name: 'Platform adı', support_email: 'Destek e-postası', support_phone: 'Destek telefonu' }
  return <form className="admin-management-form" onSubmit={submit}>
    <fieldset disabled={action.busy}>
      {fields.map(key => <label key={key}>{labels[key]} <input value={draft[key]}
        required={key === 'platform_name'} minLength={key === 'platform_name' ? 2 : undefined}
        maxLength={key === 'platform_name' ? 100 : key === 'support_email' ? 254 : 24}
        type={key === 'support_email' ? 'email' : key === 'support_phone' ? 'tel' : 'text'}
        onChange={event => { action.reset(); setDraft({ ...draft, [key]: event.target.value }) }} /></label>)}
      <label><input type="checkbox" checked={draft.maintenance_mode}
        onChange={event => { action.reset(); setDraft({ ...draft, maintenance_mode: event.target.checked }) }} /> Bakım modu</label>
      <p>Bakım modu yeni sipariş alımını durdurur. Mevcut sipariş ve ödeme işlemleri devam eder.</p>
      <label>Platform minimum sipariş tutarı (TL) <input required inputMode="decimal" value={draft.minimum_order_amount}
        onChange={event => { action.reset(); setDraft({ ...draft, minimum_order_amount: event.target.value }) }} /></label>
      <p>Sıfır girildiğinde platform genelinde alt sınır uygulanmaz.</p>
      <button disabled={!Object.keys(changes).length || !validMoney || draft.platform_name.trim().length < 2}>
        {action.busy ? 'Kaydediliyor…' : 'Platform Ayarlarını Kaydet'}
      </button>
    </fieldset>
    {action.error && <p role="alert">{action.error}</p>}
    {action.notice && <p role="status">{action.notice}</p>}
  </form>
}

export default function PlatformAyarlari({ token }: { token: string }) {
  const settings = useAdminData<Settings>('/api/platform/settings', '')
  return <>
    <LoadState {...settings} retry={settings.reload} />
    {settings.data && <SettingsForm initial={settings.data} token={token} />}
  </>
}
