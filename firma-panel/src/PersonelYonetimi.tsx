import { useCallback, useState, type FormEvent } from 'react'
import { ActionFeedback, LoadFeedback } from './OperationsFeedback'
import { readPages, useOperation, useOperationsData } from './operationsApi'
import { api } from './pricingApi'

type StaffRole = { id: number; role_code: string; assigned_at: string; revoked_at: string | null }
type Staff = {
  id: number; user_id: number; full_name: string; is_active: boolean
  joined_at: string; left_at: string | null; roles: StaffRole[]
}
type Status = 'active' | 'inactive' | 'left'
const roleLabels: Record<string, string> = {
  vendor_manager: 'Firma yöneticisi', operations_staff: 'Operasyon personeli',
  courier: 'Kurye', quality_control: 'Kalite kontrol',
}
const statusLabels: Record<Status, string> = { active: 'Aktif', inactive: 'Pasif', left: 'Ayrılmış' }
const roleName = (code: string) => roleLabels[code] ?? code
const staffStatus = (staff: Staff): Status => staff.left_at ? 'left' : staff.is_active ? 'active' : 'inactive'
const date = (value: string) => new Date(value).toLocaleString('tr-TR', { timeZone: 'Europe/Istanbul' })
const membershipPath = (id: number) => '/api/vendor-staff/' + id

function AddStaff({ roles, busy, close, save }: {
  roles: string[]; busy: boolean; close: () => void; save: (user_id: number, selectedRoles: string[]) => void
}) {
  const [userId, setUserId] = useState('')
  const [selected, setSelected] = useState<string[]>([])
  const numericId = Number(userId)
  const validId = /^[1-9][0-9]*$/.test(userId) && Number.isSafeInteger(numericId)

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (validId && selected.length) save(numericId, selected)
  }

  return <form className="operation-form" aria-label="Personel ekleme" onSubmit={submit}>
    <label>Kullanıcı numarası
      <input required inputMode="numeric" pattern="[1-9][0-9]*" maxLength={16}
        value={userId} disabled={busy} onChange={(event) => setUserId(event.target.value)} />
    </label>
    <p>Personelin mevcut hesabındaki kullanıcı numarasını girin.</p>
    <fieldset disabled={busy}>
      <legend>Atanacak görevler</legend>
      {roles.map((code) => <label key={code}><span>
        <input type="checkbox" checked={selected.includes(code)} onChange={(event) => {
          setSelected(event.target.checked ? [...selected, code] : selected.filter((role) => role !== code))
        }} /> {roleName(code)}
      </span></label>)}
    </fieldset>
    <div className="operation-actions">
      <button type="submit" disabled={busy || !validId || selected.length === 0}>Personeli ekle</button>
      <button type="button" disabled={busy} onClick={close}>Vazgeç</button>
    </div>
  </form>
}

function StaffDetails({ staff, editable, roles, busy, changeStatus, assign, revoke }: {
  staff: Staff; editable: boolean; roles: string[]; busy: boolean
  changeStatus: (status: Status) => void; assign: (code: string) => void; revoke: (id: number, code: string) => void
}) {
  const [role, setRole] = useState('')
  const [confirmLeave, setConfirmLeave] = useState(false)
  const assigned = staff.roles.filter((entry) => entry.revoked_at === null)
  const available = roles.filter((code) => !assigned.some((entry) => entry.role_code === code))
  return <section className="staff-details" aria-label="Personel ayrıntısı">
    <h3>{staff.full_name}</h3>
    <p>Kullanıcı #{staff.user_id} · Üyelik #{staff.id} · {statusLabels[staffStatus(staff)]}</p>
    <p>Katılım · {date(staff.joined_at)}{staff.left_at && <> · Ayrılış · {date(staff.left_at)}</>}</p>
    {editable && <>
      <div className="operation-actions">
        <button disabled={busy} onClick={() => changeStatus(staff.is_active ? 'inactive' : 'active')}>
          {staff.is_active ? 'Pasifleştir' : 'Etkinleştir'}
        </button>
        <button disabled={busy} onClick={() => setConfirmLeave(true)}>Ayrılış kaydı aç</button>
      </div>
      {confirmLeave && <div className="operation-tools">
        <p>Ayrılış kaydı üyeliği sona erdirir ve atanmış görevleri kaldırır.</p>
        <button disabled={busy} onClick={() => changeStatus('left')}>Ayrılışı kaydet</button>
        <button disabled={busy} onClick={() => setConfirmLeave(false)}>Vazgeç</button>
      </div>}
      {staff.is_active && available.length > 0 && <form className="operation-tools" onSubmit={(event) => {
        event.preventDefault()
        if (available.includes(role)) assign(role)
      }}>
        <label>Yeni görev<select value={role} onChange={(event) => setRole(event.target.value)} disabled={busy}>
          <option value="">Görev seçin</option>
          {available.map((code) => <option key={code} value={code}>{roleName(code)}</option>)}
        </select></label>
        <button type="submit" disabled={busy || !available.includes(role)}>Görev ata</button>
      </form>}
    </>}
    <h4>Görev geçmişi</h4>
    {staff.roles.length === 0 ? <p>Görev kaydı bulunamadı.</p> : <ul>
      {staff.roles.map((entry) => <li key={entry.id}>
        {roleName(entry.role_code)} · Atandı {date(entry.assigned_at)}
        {entry.revoked_at ? ' · Kaldırıldı ' + date(entry.revoked_at) : editable && <>
          {' '}<button disabled={busy} onClick={() => revoke(entry.id, entry.role_code)}>
            {roleName(entry.role_code)} görevini kaldır
          </button>
        </>}
      </li>)}
    </ul>}
  </section>
}

export default function PersonelYonetimi({ token, vendorId, actorId, ownerUserId }: {
  token: string; vendorId: number; actorId: number; ownerUserId: number | undefined
}) {
  const [search, setSearch] = useState('')
  const [status, setStatus] = useState('')
  const [addOpen, setAddOpen] = useState(false)
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const path = '/api/vendor-staff/vendor/' + vendorId
  const isOwner = actorId === ownerUserId
  const roles = Object.keys(roleLabels).filter((code) => isOwner || code !== 'vendor_manager')
  const load = useCallback(() => readPages<Staff>(path, token), [path, token])
  const records = useOperationsData(load)
  const action = useOperation(records.reload)
  const selected = records.data?.find((row) => row.id === selectedId)
  const query = search.trim().toLocaleLowerCase('tr-TR')
  const rows = records.data?.filter((row) => {
    const terms = [row.full_name, String(row.user_id), ...row.roles.filter((entry) => !entry.revoked_at).map((entry) => roleName(entry.role_code))]
    return (!status || staffStatus(row) === status) && terms.some((term) => term.toLocaleLowerCase('tr-TR').includes(query))
  })
  const editable = selected && selected.left_at === null && selected.user_id !== ownerUserId &&
    (isOwner || (selected.user_id !== actorId && !selected.roles.some((entry) => entry.role_code === 'vendor_manager' && !entry.revoked_at)))

  return <section className="content-card">
    <h2>Firma Personeli</h2>
    <div className="operation-tools">
      <label>Ad, kullanıcı numarası veya görev<input value={search} onChange={(event) => setSearch(event.target.value)} /></label>
      <label>Üyelik durumu<select value={status} onChange={(event) => setStatus(event.target.value)}>
        <option value="">Tümü</option>
        {Object.entries(statusLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
      </select></label>
      <button disabled={action.busy || records.loading} onClick={records.reload}>Kayıtları yenile</button>
      {records.data && <button disabled={action.busy} onClick={() => {
        action.reset(); setSelectedId(null); setAddOpen(true)
      }}>Yeni personel</button>}
    </div>
    <LoadFeedback {...records} />
    <ActionFeedback {...action} />
    {addOpen && <AddStaff roles={roles} busy={action.busy} close={() => { setAddOpen(false); action.reset() }}
      save={(user_id, selectedRoles) => void action.run(async () => {
        const added = await api<Staff>(path, token, 'POST', { user_id, roles: selectedRoles })
        setSearch(''); setStatus(''); setSelectedId(added.id)
      }, 'Personel üyeliği kaydedildi.', () => setAddOpen(false))} />}
    {rows && (rows.length === 0 ? <p>Personel bulunamadı.</p> : <div className="operation-table">
      <table>
        <thead><tr><th scope="col">Personel</th><th scope="col">Kullanıcı</th><th scope="col">Atanan görevler</th>
          <th scope="col">Üyelik</th><th scope="col">Ayrıntı</th></tr></thead>
        <tbody>{rows.map((row) => <tr key={row.id}>
          <th scope="row">{row.full_name}</th><td>#{row.user_id}</td>
          <td>{row.roles.filter((entry) => !entry.revoked_at).map((entry) => roleName(entry.role_code)).join(', ') || '—'}</td>
          <td>{statusLabels[staffStatus(row)]}</td>
          <td><button disabled={action.busy} aria-expanded={selectedId === row.id} aria-label={row.full_name + ' ayrıntısı'}
            onClick={() => { setSelectedId(selectedId === row.id ? null : row.id); setAddOpen(false); action.reset() }}>İncele</button></td>
        </tr>)}</tbody>
      </table>
    </div>)}
    {selected && <StaffDetails key={selected.id} staff={selected} editable={Boolean(editable)} roles={roles} busy={action.busy}
      changeStatus={(value) => void action.run(
        () => api(membershipPath(selected.id) + '/status', token, 'PATCH', { status: value }),
        value === 'left' ? 'Ayrılış kaydedildi.' : 'Personel durumu güncellendi.',
      )}
      assign={(role_code) => void action.run(
        () => api(membershipPath(selected.id) + '/roles', token, 'POST', { role_code }), 'Görev atandı.',
      )}
      revoke={(id, code) => void action.run(
        () => api(membershipPath(selected.id) + '/roles/' + id + '/revoke', token, 'PATCH'), roleName(code) + ' görevi kaldırıldı.',
      )} />}
  </section>
}
