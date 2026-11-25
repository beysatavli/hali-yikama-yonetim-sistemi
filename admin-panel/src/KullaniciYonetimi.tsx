import { useState } from 'react'
import { LoadState, PageNav } from './AdminListControls'
import { dateTime, pagePath, useAdminData, type Page } from './adminData'

type User = { id: number; full_name: string; email: string | null; is_active: boolean; roles: string[]; order_count: number }
type UserDetail = User & { phone_number: string; created_at: string }
type UserPage = Page<User> & { role_options: { code: string; name: string }[] }

function UserDetails({ token, id, close }: { token: string; id: number; close: () => void }) {
  const detail = useAdminData<UserDetail>('/api/admin/users/' + id, token)
  return <section className="api-detail" aria-label="Kullanıcı ayrıntısı">
    <button onClick={close}>Ayrıntıyı Kapat</button>
    <LoadState {...detail} retry={detail.reload} />
    {detail.data && <><h3>{detail.data.full_name}</h3>
      <dl><dt>Telefon</dt><dd>{detail.data.phone_number}</dd>
        <dt>Kayıt tarihi</dt><dd>{dateTime(detail.data.created_at)}</dd></dl>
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
    {selected !== null && <UserDetails key={selected} token={token} id={selected} close={() => setSelected(null)} />}
  </section>
}
