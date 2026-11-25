import { useState, type FormEvent } from 'react'
import { LoadState, PageNav } from './AdminListControls'
import { pagePath, useAdminAction, useAdminData, type Page } from './adminData'
import { request } from './api'

const channels = { in_app: 'Uygulama içi', email: 'E-posta', sms: 'SMS', push: 'Push' }
const types = {
  order_status: 'Sipariş durumu', appointment: 'Randevu', quote: 'Teklif', payment: 'Ödeme',
  refund: 'İade', complaint: 'Şikâyet', review: 'Yorum', system: 'Sistem',
}
type Channel = keyof typeof channels
type Type = keyof typeof types
type TemplateWrite = {
  template_key: string; notification_type: Type; channel: Channel; locale: string
  title_template: string | null; body_template: string; provider_template_reference: string | null
}
type Template = TemplateWrite & { id: number; is_active: boolean }
type Preview = { title: string | null; body: string }
const path = '/api/admin/notification-templates'

function TemplateForm({ template, busy, save, close }: {
  template: Template | null; busy: boolean; save: (body: TemplateWrite) => void; close: () => void
}) {
  const [channel, setChannel] = useState<Channel>(template?.channel ?? 'in_app')
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const values = new FormData(event.currentTarget)
    const value = (name: string) => String(values.get(name) ?? '')
    save({
      template_key: value('template_key').trim(), notification_type: value('notification_type') as Type,
      channel, locale: value('locale').trim(), title_template: value('title_template').trim() || null,
      body_template: value('body_template'), provider_template_reference: value('provider_template_reference').trim() || null,
    })
  }
  return <form className="api-decision admin-management-form" aria-label={template ? 'Şablon düzenleme' : 'Şablon oluşturma'} onSubmit={submit}>
    <h3>{template ? 'Bildirim şablonunu düzenle' : 'Yeni bildirim şablonu'}</h3>
    <fieldset disabled={busy}>
      <label>Şablon anahtarı<input name="template_key" required pattern="[a-z][a-z0-9_]{1,79}" maxLength={80}
        defaultValue={template?.template_key ?? ''} /></label>
      <label>Bildirim türü<select name="notification_type" defaultValue={template?.notification_type ?? 'system'}>
        {Object.entries(types).map(([code, label]) => <option key={code} value={code}>{label}</option>)}
      </select></label>
      <label>Kanal<select value={channel} onChange={(event) => setChannel(event.target.value as Channel)}>
        {Object.entries(channels).map(([code, label]) => <option key={code} value={code}>{label}</option>)}
      </select></label>
      <label>Dil kodu<input name="locale" required pattern="[a-z]{2}(-[A-Z]{2})?" maxLength={5} defaultValue={template?.locale ?? 'tr-TR'} /></label>
      <label>Başlık<input name="title_template" maxLength={200} required={channel !== 'sms'}
        defaultValue={template?.title_template ?? ''} /></label>
      <label>Mesaj<textarea name="body_template" rows={5} required maxLength={16000} defaultValue={template?.body_template ?? ''} /></label>
      <p>Değişken için <code>$siparis_no</code>, dolar işareti için <code>$$</code> kullanın.</p>
      <label>Sağlayıcı şablon referansı<input name="provider_template_reference" maxLength={255}
        defaultValue={template?.provider_template_reference ?? ''} /></label>
      <div className="api-controls">
        <button type="submit">{template ? 'Değişiklikleri kaydet' : 'Pasif şablon oluştur'}</button>
        <button type="button" onClick={close}>Vazgeç</button>
      </div>
    </fieldset>
  </form>
}

function TemplatePreview({ template, token, close }: { template: Template; token: string; close: () => void }) {
  const source = (template.title_template ?? '') + '\n' + template.body_template
  const names = Array.from(new Set(Array.from(source.matchAll(/[$][$]|[$][{]([a-zA-Z_][a-zA-Z_0-9]*)[}]|[$]([a-zA-Z_][a-zA-Z_0-9]*)/g))
    .map((entry) => entry[1] ?? entry[2]).filter(Boolean)))
  const [preview, setPreview] = useState<Preview>()
  const action = useAdminAction()

  function renderPreview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    setPreview(undefined)
    void action.run(async () => {
      const variables = Object.fromEntries(names.map((name) => [name, String(fields.get(name) ?? '')]))
      setPreview(await request<Preview>(path + '/' + template.id + '/preview', token, 'POST', { variables }))
    })
  }

  return <section className="api-detail" aria-label="Bildirim önizlemesi">
    <h3>Şablon önizlemesi · {template.template_key}</h3>
    <form className="api-decision" onSubmit={renderPreview} onChange={() => setPreview(undefined)}>
      <fieldset className="admin-management-form" disabled={action.busy}>
        {names.map((name) => <label key={name}>{name}<input name={name} maxLength={500} /></label>)}
        <div className="api-controls">
          <button type="submit">Önizlemeyi oluştur</button>
          <button type="button" onClick={close}>Önizlemeyi kapat</button>
        </div>
      </fieldset>
    </form>
    {action.error && <p role="alert">{action.error}</p>}
    {preview && <article className="template-preview" aria-label="Önizleme sonucu">
      {preview.title && <h4>{preview.title}</h4>}
      <p>{preview.body}</p>
    </article>}
  </section>
}

export default function NotificationTemplates({ token }: { token: string }) {
  const [offset, setOffset] = useState(0)
  const [filterChannel, setFilterChannel] = useState('')
  const [filterActive, setFilterActive] = useState('')
  const [form, setForm] = useState<Template | null>()
  const [preview, setPreview] = useState<Template>()
  const records = useAdminData<Page<Template>>(pagePath(path, offset, { channel: filterChannel, is_active: filterActive }), token)
  const action = useAdminAction()

  function selectForm(item: Template | null) {
    action.reset()
    setPreview(undefined)
    setForm(item)
  }

  return <>
    <div className="api-controls">
      <label>Bildirim kanalı<select value={filterChannel} onChange={(event) => { setFilterChannel(event.target.value); setOffset(0) }}>
        <option value="">Tümü</option>
        {Object.entries(channels).map(([code, label]) => <option key={code} value={code}>{label}</option>)}
      </select></label>
      <label>Şablon durumu<select value={filterActive} onChange={(event) => { setFilterActive(event.target.value); setOffset(0) }}>
        <option value="">Tümü</option><option value="true">Etkin</option><option value="false">Pasif</option>
      </select></label>
      <button disabled={action.busy} onClick={() => selectForm(null)}>Yeni şablon</button>
    </div>
    <LoadState {...records} retry={records.reload} />
    {action.error && <p role="alert">{action.error}</p>}
    {action.notice && <p role="status">{action.notice}</p>}
    {form !== undefined && <TemplateForm template={form} key={form?.id ?? 'new'} busy={action.busy}
      close={() => { setForm(undefined); action.reset() }} save={(body) => void action.run(async () => {
        await request(form ? path + '/' + form.id : path, token, form ? 'PUT' : 'POST', form ? body : { ...body, is_active: false })
        setForm(undefined)
        if (!form) { setOffset(0); setFilterChannel(''); setFilterActive('') }
        records.reload()
      }, form ? 'Bildirim şablonu düzenlendi.' : 'Bildirim şablonu oluşturuldu.')} />}
    {preview && <TemplatePreview key={preview.id} template={preview} token={token} close={() => setPreview(undefined)} />}
    {records.data && <>
      {records.data.items.length === 0 ? <p>Bildirim şablonu bulunamadı.</p> : <div className="api-table">
        <table aria-label="Bildirim şablonları">
          <thead><tr>{['Şablon', 'Tür', 'Kanal', 'Dil', 'Durum', 'İşlem'].map((label) =>
            <th scope="col" key={label}>{label}</th>)}</tr></thead>
          <tbody>{records.data.items.map((item) => <tr key={item.id}>
            <th scope="row">{item.template_key}{item.title_template && <small>{item.title_template}</small>}</th>
            <td>{types[item.notification_type]}</td><td>{channels[item.channel]}</td><td>{item.locale}</td>
            <td>{item.is_active ? 'Etkin' : 'Pasif'}</td>
            <td><div className="management-actions">
              <button disabled={action.busy} onClick={() => selectForm(item)}>Düzenle</button>
              <button disabled={action.busy} onClick={() => { action.reset(); setForm(undefined); setPreview(item) }}>Önizle</button>
              <button disabled={action.busy} onClick={() => void action.run(async () => {
                await request(path + '/' + item.id + '/status', token, 'PATCH', { is_active: !item.is_active })
                records.reload()
              }, item.is_active ? 'Şablon pasifleştirildi.' : 'Şablon etkinleştirildi.')}>
                {item.is_active ? 'Pasifleştir' : 'Etkinleştir'}
              </button>
            </div></td>
          </tr>)}</tbody>
        </table>
      </div>}
      <PageNav offset={offset} more={records.data.has_more} onChange={setOffset} />
    </>}
  </>
}
