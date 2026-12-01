import { useState } from 'react'
import { LoadState, PageNav } from './AdminListControls'
import { request } from './api'
import { dateTime, pagePath, useAdminAction, useAdminData, type Page } from './adminData'

type User = { id: number; full_name: string; email: string | null; is_active: boolean; roles: string[]; order_count: number }
type UserDetail = User & { phone_number: string; created_at: string }
type UserPage = Page<User> & { role_options: { code: string; name: string }[] }

const managedRoles = { customer: 'Müşteri', admin: 'Yönetici' } as const
type ManagedRole = keyof typeof managedRoles

function UserDetails({ token, id, close, refreshList }: { token: string; id: number; close: () => void; refreshList: () => void }) {
  const detail = useAdminData<UserDetail>('/api/admin/users/' + id, token)
  const actor = useAdminData<{ id: number; roles: string[] }>('/api/users/me', token)
  const action = useAdminAction()
  const [role, setRole] = useState<ManagedRole>('customer')
  const [reason, setReason] = useState('')
  const canManage = actor.data?.roles.includes('super_admin') && actor.data.id !== id
  const assigned = detail.data ? !detail.data.roles.includes(role) : false
  return <section className="api-detail" aria-label="Kullanıcı ayrıntısı">
    <button onClick={close} disabled={action.busy}>Ayrıntıyı Kapat</button>
    <LoadState {...detail} retry={detail.reload} />
    <LoadState {...actor} retry={actor.reload} />
    {action.notice && <p role="status">{action.notice}</p>}
    {detail.data && <><h3>{detail.data.full_name}</h3>
      <dl><dt>Telefon</dt><dd>{detail.data.phone_number}</dd>
        <dt>Kayıt tarihi</dt><dd>{dateTime(detail.data.created_at)}</dd></dl>
      {canManage && <form className="api-decision" onSubmit={event => {
        event.preventDefault()
        if (!reason.trim() || action.busy) return
        void action.run(async () => {
          await request<void>(`/api/admin/users/${id}/roles/${role}`, token, 'PUT', { assigned, reason: reason.trim() })
          setReason(''); detail.reload(); refreshList()
        }, 'Kullanıcı rolü kaydedildi.')
      }}>
        <label>Yönetilecek rol <select value={role} disabled={action.busy}
          onChange={event => { setRole(event.target.value as ManagedRole); action.reset() }}>
          {Object.entries(managedRoles).map(([code, name]) => <option key={code} value={code}>{name}</option>)}
        </select></label>
        <label>Rol değişikliği gerekçesi <textarea required maxLength={500} value={reason} disabled={action.busy}
          onChange={event => setReason(event.target.value)} /></label>
        <button disabled={action.busy || !reason.trim()}>{assigned ? 'Rolü Ata' : 'Rolü Geri Al'}</button>
        {action.error && <p role="alert">{action.error}</p>}
      </form>}

    </>}
  </section>
}

export default function KullaniciYonetimi({ token }: { token: string }) {
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [role, setRole] = useState('')
  const [active, setActive] = useState('')
  const [offset, setOffset] = useState(0)
  const [selected, setSelected] = useState<number | null>(null)
  const users = useAdminData<UserPage>(pagePath('/api/admin/users', offset, { q: query, role, is_active: active }), token)
  const roles = users.data?.role_options ?? []
  const reset = () => { setOffset(0); setSelected(null) }

  return <section className="content-card">
    <h2>Kullanıcı Hesapları</h2>
    <form className="api-controls" onSubmit={(event) => { event.preventDefault(); setQuery(search.trim()); reset() }}>
      <label>İsim veya e-posta<input value={search} onChange={(event) => setSearch(event.target.value)} maxLength={254} /></label>
      <label>Rol<select value={role} onChange={(event) => { setRole(event.target.value); reset() }}>
        <option value="">Tümü</option>
        {role && !roles.some((item) => item.code === role) && <option value={role}>{role}</option>}
        {roles.map((item) => <option key={item.code} value={item.code}>{item.name}</option>)}
      </select></label>
      <label>Durum<select value={active} onChange={(event) => { setActive(event.target.value); reset() }}>
        <option value="">Tümü</option><option value="true">Aktif</option><option value="false">Pasif</option>
      </select></label>
      <button type="submit">Ara</button>
    </form>
    <LoadState {...users} retry={users.reload} />
    {users.data && <>
      {users.data.items.length === 0 ? <p>Kullanıcı bulunamadı.</p> : <div className="api-table"><table>
        <thead><tr>{['Ad Soyad', 'E-posta', 'Roller', 'Durum', 'Sipariş Adedi', 'Ayrıntı']
          .map((label) => <th key={label} scope="col">{label}</th>)}</tr></thead>
        <tbody>{users.data.items.map((user) => <tr key={user.id}>
          <th scope="row">{user.full_name}</th><td>{user.email ?? '—'}</td>
          <td>{user.roles.map((code) => roles.find((item) => item.code === code)?.name ?? code).join(', ') || '—'}</td>
          <td>{user.is_active ? 'Aktif' : 'Pasif'}</td><td>{user.order_count}</td>
          <td><button aria-label={user.full_name + ' ayrıntısı'} onClick={() => setSelected(user.id)}>İncele</button></td>
        </tr>)}</tbody>
      </table></div>}
      <PageNav offset={offset} more={users.data.has_more} onChange={(value) => { setOffset(value); setSelected(null) }} />
    </>}
    {selected !== null && <UserDetails key={selected} token={token} id={selected} refreshList={users.reload} close={() => setSelected(null)} />}
  </section>
}
