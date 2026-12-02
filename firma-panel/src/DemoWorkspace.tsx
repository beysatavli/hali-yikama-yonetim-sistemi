import { useEffect, useState } from 'react'
import FacilityWorkspace from './FacilityWorkspace'
import FirmaProfilAyarlari from './FirmaProfilAyarlari'
import ServiceAreaSettings from './ServiceAreaSettings'
import HaliFiyatYonetimi from './HaliFiyatYonetimi'
import type { FormEvent } from 'react'
import { ApiError, dateLabel, label, request, vendorScopes } from './api'
import type { Appointment, Context, Options, Order, Session, Slot, Staff, Task, Vehicle, Vendor } from './api'

type Bundle = { orders: Order[]; appointments: Appointment[]; staff: Staff[]; vehicles: Vehicle[]; tasks: Task[]; slots: Slot[]; options: Options; contexts: Record<number, Context> }
const empty: Bundle = { orders: [], appointments: [], staff: [], vehicles: [], tasks: [], slots: [], options: { staff: [], vehicles: [] }, contexts: {} }
const pages = ['Genel Bakış', 'Sipariş Yönetimi', 'Tesis ve Teklifler', 'Randevular', 'Personel Yönetimi', 'Araç ve Teslimatlar']
const message = (error: unknown) => error instanceof Error ? error.message : 'İşlem tamamlanamadı.'

export default function DemoWorkspace({ session, onLogout }: { session: Session; onLogout: () => void }) {
  const [vendors, setVendors] = useState<Vendor[]>([])
  const [vendorId, setVendorId] = useState(0)
  const [page, setPage] = useState('Genel Bakış')
  const [data, setData] = useState<Bundle>(empty)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState('')
  const [appointmentId, setAppointmentId] = useState('')
  const [staffId, setStaffId] = useState('')
  const [vehicleId, setVehicleId] = useState('')
  const [candidate, setCandidate] = useState('')
  const [role, setRole] = useState('courier')
  const [plate, setPlate] = useState('')
  const [model, setModel] = useState('')
  const [slotStart, setSlotStart] = useState('')
  const [slotType, setSlotType] = useState<'pickup' | 'delivery' | 'return'>('pickup')
  const [revision, setRevision] = useState(0)
  const vendor = vendors.find(item => item.id === vendorId)
  const roles = vendor?.roles || []
  const dispatch = roles.some(value => ['vendor_owner', 'vendor_manager', 'operations_staff'].includes(value))
  const manageStaff = roles.some(value => ['vendor_owner', 'vendor_manager'].includes(value))
  const courier = roles.includes('courier')
  const inspect = dispatch || roles.includes('quality_control')
  const canComplete = roles.some(value => ['vendor_owner', 'vendor_manager', 'courier'].includes(value))

  useEffect(() => {
    let alive = true
    vendorScopes(session).then(scopes => { if (alive) { setVendors(scopes); setVendorId(scopes[0]?.id || 0); if (!scopes.length) setLoading(false) } })
      .catch(reason => { if (alive) { setError(message(reason)); setLoading(false) } })
    return () => { alive = false }
  }, [session])

  useEffect(() => {
    let alive = true
    let loading = false
    async function load() {
      if (loading) return
      loading = true
      try {
        if (!vendorId || (!inspect && !courier)) return
        const token = session.token
        const [orders, appointments, staff, vehicles, tasks, slots, options] = await Promise.all([
          inspect ? request<Order[]>(`/api/orders/vendor/${vendorId}`, token) : Promise.resolve([]),
          dispatch ? request<Appointment[]>(`/api/appointments/vendor/${vendorId}`, token) : Promise.resolve([]),
          manageStaff ? request<Staff[]>(`/api/vendor-staff/vendor/${vendorId}`, token) : Promise.resolve([]),
          dispatch ? request<Vehicle[]>(`/api/vehicles/vendor/${vendorId}`, token) : Promise.resolve([]),
          dispatch || courier ? request<Task[]>(`/api/transport-tasks/vendor/${vendorId}`, token) : Promise.resolve([]),
          dispatch ? request<Slot[]>(`/api/vendor-time-slots/vendor/${vendorId}?include_unavailable=true&limit=200`, token) : Promise.resolve([]),
          dispatch ? request<Options>(`/api/transport-tasks/vendor/${vendorId}/assignment-options`, token) : Promise.resolve(empty.options),
        ])
        const pairs = await Promise.all(tasks.map(async task => [task.id, await request<Context>(`/api/transport-tasks/${task.id}/context`, token)] as const))
        if (alive) setData({ orders, appointments, staff, vehicles, tasks, slots, options, contexts: Object.fromEntries(pairs) })
      } catch (reason) { if (alive) setError(message(reason)) }
      finally { loading = false; if (alive) setLoading(false) }
    }
    const initial = window.setTimeout(() => { void load() }, 0)
    const timer = window.setInterval(() => { void load() }, 8000)
    return () => { alive = false; window.clearTimeout(initial); window.clearInterval(timer) }
  }, [vendorId, dispatch, courier, inspect, manageStaff, session.token, revision])

  function refresh() { setLoading(true); setRevision(value => value + 1) }

  async function act(key: string, job: () => Promise<unknown>, success: string) {
    if (busy) return
    setBusy(key); setError(''); setNotice('')
    try { await job(); setNotice(success) }
    catch (reason) { setError(message(reason)); if (reason instanceof ApiError && reason.status === 401) onLogout() }
    finally { refresh(); setBusy('') }
  }
  const post = <T,>(path: string, body?: unknown) => request<T>(path, session.token, 'POST', body)
  const patch = <T,>(path: string, body: unknown) => request<T>(path, session.token, 'PATCH', body)
  const plan = (id: number) => patch(`/api/orders/${id}/status?new_status=pickup_scheduled`, {})
  async function approve(appointment: Appointment) {
    await patch(`/api/appointments/${appointment.id}/status`, { status: 'confirmed' })
    if (manageStaff && appointment.appointment_type === 'pickup' && data.orders.find(item => item.id === appointment.order_id)?.status === 'pending') {
      try { await plan(appointment.order_id) }
      catch (reason) { throw new Error(`Randevu onaylandı. Sipariş alımı ayrıca planlanmalı: ${message(reason)}`, { cause: reason }) }
    }
  }
  const assigned = new Set(data.tasks.filter(task => task.status !== 'cancelled').map(task => task.appointment_id))
  const ready = data.appointments.filter(appointment => appointment.status === 'confirmed' && !assigned.has(appointment.id))
  const nav = dispatch ? pages.filter(item => item !== 'Personel Yönetimi' || manageStaff) : inspect ? ['Tesis ve Teklifler'] : ['Genel Bakış', 'Araç ve Teslimatlar']
  if (manageStaff) nav.push('Halı ve Fiyat Yönetimi', 'Hizmet Bölgeleri', 'Firma Ayarları')
  const currentPage = nav.includes(page) ? page : nav[0]
  function submit(event: FormEvent, key: string, job: () => Promise<unknown>, success: string) { event.preventDefault(); void act(key, job, success) }

  return <div className="firma-layout">
    <aside className="sidebar"><h2>Halı Yıkama</h2><p>Firma Yönetim Paneli<br /><small>Demo 0.1 · Yerel</small></p>
      <nav aria-label="Firma menüsü">{nav.map(item => <button key={item} className={currentPage === item ? 'active' : ''} disabled={!!busy} onClick={() => setPage(item)}>{!dispatch && item === 'Araç ve Teslimatlar' ? 'Görevlerim' : item}</button>)}</nav>
      <div className="sidebar-note">Sipariş, alım, tesis kontrolü ve teslimat.</div><button onClick={onLogout}>Çıkış yap</button>
    </aside>
    <main className="main-content"><header><div><h1>{!dispatch && currentPage === 'Araç ve Teslimatlar' ? 'Görevlerim' : currentPage}</h1><p>{session.user.full_name} · {roles.map(label).join(', ')}</p></div>
      <div className="toolbar">{vendors.length > 1 ? <select aria-label="Firma" disabled={!!busy} value={vendorId} onChange={event => { setData(empty); setLoading(true); setError(''); setNotice(''); setAppointmentId(''); setStaffId(''); setVehicleId(''); setVendorId(Number(event.target.value)) }}>{vendors.map(item => <option key={item.id} value={item.id}>{item.company_name}</option>)}</select> : <strong>{vendor?.company_name}</strong>}
        <button className="secondary" disabled={loading || !!busy} onClick={() => { setError(''); refresh() }}>Yenile</button></div></header>
      {error && <div className="alert error" role="alert">{error}</div>}{notice && <div className="alert success" role="status">{notice}</div>}
      {loading ? <section className="content-card" role="status">Kayıtlar yükleniyor…</section> : !vendor ? <section className="content-card">Aktif, onaylı firma üyeliği bulunamadı. Firma hesabınızı veya üyeliğinizi kontrol edin.</section> : !inspect && !courier ? <section className="content-card">Bu sürüm firma yönetimi ve kurye alım işlemlerini kapsıyor. Diğer operasyon ekranları sonraki sürümde açılacak.</section> : <>
        {currentPage === 'Genel Bakış' && <><div className="stats-grid">{[
          ...(dispatch ? [['Siparişler', data.orders.length], ['Onay bekleyen', data.appointments.filter(item => item.status === 'requested').length]] : []),
          ['Açık taşıma görevi', data.tasks.filter(task => ['assigned', 'in_progress'].includes(task.status)).length], ['Tamamlanan görev', data.tasks.filter(task => task.status === 'completed').length],
        ].map(([name, count]) => <div className="stat-card" key={name}><h3>{name}</h3><p>{count}</p></div>)}</div>
          <section className="content-card"><h2>Taşıma operasyonu</h2><p>{dispatch ? 'Müşterinin talebini onaylayın, uygun kurye ve aracı atayın.' : 'Atandığınız taşıma görevlerini buradan takip edin.'}</p>
            <div className="toolbar"><button onClick={() => setPage(dispatch ? 'Randevular' : 'Araç ve Teslimatlar')}>{dispatch ? 'Randevulara git' : 'Görevlerimi gör'}</button>
              <a href={import.meta.env.VITE_CUSTOMER_URL || 'http://localhost:8080'} target="_blank" rel="noreferrer">Müşteri ekranını aç ↗</a></div></section></>}

        {currentPage === 'Tesis ve Teklifler' && inspect && <FacilityWorkspace key={vendorId} session={session} vendor={vendor} onLogout={onLogout} onBusyChange={setBusy} />}
        {currentPage === 'Halı ve Fiyat Yönetimi' && manageStaff &&
          <HaliFiyatYonetimi key={vendorId} vendorId={vendorId} token={session.token} onBusyChange={setBusy} />}
        {currentPage === 'Hizmet Bölgeleri' && manageStaff &&
          <ServiceAreaSettings key={vendorId} vendorId={vendorId} token={session.token} onBusyChange={setBusy} />}
        {currentPage === 'Firma Ayarları' && manageStaff && <FirmaProfilAyarlari key={vendorId} token={session.token} vendorId={vendorId}
          onSaved={name => setVendors(items => items.map(item => item.id === vendorId ? { ...item, company_name: name } : item))} />}

        {currentPage === 'Sipariş Yönetimi' && dispatch && <section className="content-card"><h2>Müşteri siparişleri</h2><div className="table-wrap"><table><thead><tr><th>Sipariş</th><th>Müşteri / halılar</th><th>Alım adresi</th><th>Durum</th><th>İşlem</th></tr></thead><tbody>{data.orders.map(order => <tr key={order.id}><td>#{order.id}</td>
          <td>{order.addresses[0]?.recipient_name}<small>{order.items.map(item => item.declared_name).join(', ')}</small></td><td>{order.addresses[0]?.address_line}<small>{order.addresses[0]?.district_name}</small></td><td><span className="badge">{label(order.status)}</span></td><td>{order.status === 'pending' && data.appointments.some(item => item.order_id === order.id && item.status === 'confirmed') && (manageStaff ? <button disabled={!!busy} onClick={() => void act(`plan-${order.id}`, () => plan(order.id), 'Sipariş alıma planlandı.')}>Alımı planla</button> : <small>Firma sahibi veya yöneticisi alımı planlamalı.</small>)}</td></tr>)}</tbody></table></div>{!data.orders.length && <p>Henüz sipariş yok. Müşteri ekranından ilk siparişi oluşturabilirsiniz.</p>}</section>}

        {currentPage === 'Randevular' && dispatch && <><section className="content-card"><h2>Taşıma randevuları</h2><div className="table-wrap"><table><thead><tr><th>Sipariş</th><th>Tarih</th><th>Tür / durum</th><th>İşlem</th></tr></thead><tbody>{data.appointments.map(appointment => <tr key={appointment.id}><td>#{appointment.order_id}</td><td>{data.slots.find(slot => slot.id === appointment.time_slot_id) ? dateLabel(data.slots.find(slot => slot.id === appointment.time_slot_id)!.starts_at) : '—'}</td><td>{label(appointment.appointment_type)}<small>{label(appointment.status)}</small></td><td><div className="toolbar">{appointment.status === 'requested' && appointment.proposal_source === 'customer' && <>
          <button disabled={!!busy} onClick={() => void act(`confirm-${appointment.id}`, () => approve(appointment), appointment.appointment_type === 'return' ? 'Geri teslim randevusu onaylandı.' : 'Randevu onaylandı.')}>Onayla</button><button className="secondary" disabled={!!busy} onClick={() => void act(`reject-${appointment.id}`, () => patch(`/api/appointments/${appointment.id}/status`, { status: 'rejected' }), 'Talep reddedildi.')}>Reddet</button></>}
          {appointment.status === 'confirmed' && !assigned.has(appointment.id) && <button className="secondary" onClick={() => { setAppointmentId(String(appointment.id)); setPage('Araç ve Teslimatlar') }}>Görev ata</button>}</div></td></tr>)}</tbody></table></div>{!data.appointments.length && <p>Henüz randevu talebi yok.</p>}</section>
          <section className="content-card"><h2>Yeni saat aralığı</h2><form className="demo-form" onSubmit={event => submit(event, 'slot', async () => {
            const start = new Date(slotStart); await post(`/api/vendor-time-slots/vendor/${vendorId}`, { slot_type: slotType, starts_at: start.toISOString(), ends_at: new Date(start.getTime() + 2 * 3600000).toISOString(), max_appointments: 10 }); setSlotStart('')
          }, `İki saatlik ${slotType === 'return' ? 'geri teslim' : label(slotType).toLocaleLowerCase('tr-TR')} aralığı açıldı.`)}><label>Randevu türü<select value={slotType} onChange={event => setSlotType(event.target.value as typeof slotType)}><option value="pickup">Alım</option><option value="delivery">Teslimat</option><option value="return">Geri teslim</option></select></label><label>Başlangıç<input type="datetime-local" required value={slotStart} onChange={event => setSlotStart(event.target.value)} /></label><button disabled={!!busy}>Saat aralığı aç</button></form></section></>}

        {currentPage === 'Personel Yönetimi' && manageStaff && <><section className="content-card"><h2>Firma personeli</h2><div className="table-wrap"><table><thead><tr><th>Personel</th><th>Görev</th><th>Durum</th><th>İşlem</th></tr></thead><tbody>{data.staff.map(staff => <tr key={staff.id}><td>{staff.full_name}<small>Kullanıcı #{staff.user_id}</small></td><td>{staff.roles.filter(item => !item.revoked_at).map(item => label(item.role_code)).join(', ')}</td><td>{staff.left_at ? 'Ayrılmış' : staff.is_active ? 'Aktif' : 'Pasif'}</td><td>{!staff.left_at && <button className="secondary" disabled={!!busy} onClick={() => void act(`staff-${staff.id}`, () => patch(`/api/vendor-staff/${staff.id}/status`, { status: staff.is_active ? 'inactive' : 'active' }), 'Personel durumu güncellendi.')}>{staff.is_active ? 'Pasifleştir' : 'Aktifleştir'}</button>}</td></tr>)}</tbody></table></div></section>
          <section className="content-card"><h2>Mevcut kullanıcıyı personel ekle</h2><p>Çalışanın Profil ekranındaki kullanıcı numarasını girin.</p><form className="demo-form" onSubmit={event => submit(event, 'staff-add', async () => { await post(`/api/vendor-staff/vendor/${vendorId}`, { user_id: Number(candidate), roles: [role] }); setCandidate('') }, 'Personel eklendi. Yeni görevi kullanmak için çalışan yeniden giriş yapmalı.')}>
            <label>Kullanıcı numarası<input type="number" min="1" required value={candidate} onChange={event => setCandidate(event.target.value)} /></label><label>Görev<select value={role} onChange={event => setRole(event.target.value)}>{['courier', 'operations_staff', 'quality_control', ...(roles.includes('vendor_owner') ? ['vendor_manager'] : [])].map(value => <option key={value} value={value}>{label(value)}</option>)}</select></label><button disabled={!!busy}>Personel ekle</button></form></section></>}

        {currentPage === 'Araç ve Teslimatlar' && <>
          {dispatch && <section className="content-card"><h2>Onaylı randevuya taşıma görevi ata</h2><form className="demo-form" onSubmit={event => submit(event, 'assign', async () => { await post('/api/transport-tasks/', { appointment_id: Number(appointmentId), staff_id: Number(staffId), vehicle_id: Number(vehicleId) }); setAppointmentId(''); setStaffId(''); setVehicleId('') }, 'Taşıma görevi atandı.')}>
            <label>Randevu<select required value={appointmentId} onChange={event => setAppointmentId(event.target.value)}><option value="">Randevu seçin</option>{ready.map(item => <option key={item.id} value={item.id}>Sipariş #{item.order_id} · {label(item.appointment_type)}</option>)}</select></label>
            <label>Kurye<select required value={staffId} onChange={event => setStaffId(event.target.value)}><option value="">Kurye seçin</option>{data.options.staff.map(item => <option key={item.staff_id} value={item.staff_id}>{item.full_name}</option>)}</select></label>
            <label>Araç<select required value={vehicleId} onChange={event => setVehicleId(event.target.value)}><option value="">Araç seçin</option>{data.options.vehicles.map(item => <option key={item.vehicle_id} value={item.vehicle_id}>{item.license_plate}</option>)}</select></label><button disabled={!!busy || !ready.length}>Görev ata</button></form>{!ready.length && <p>Atanmayı bekleyen onaylı randevu yok.</p>}</section>}
          <section className="content-card"><h2>{dispatch ? 'Taşıma görevleri' : 'Bana atanan görevler'}</h2>{!data.tasks.length && <p>Henüz atanmış görev yok.</p>}<div className="task-grid">{data.tasks.map(task => {
            const context = data.contexts[task.id]
            const pickup = context.appointment_type === 'pickup'
            const delivery = context.appointment_type === 'delivery'
            const handoffName = delivery ? 'Teslimat' : 'Geri teslim'
            const canRecordHandoff = delivery ? context.can_record_delivery : context.can_record_return
            const openOrderStages = delivery
              ? ['ready_for_delivery', 'out_for_delivery'].includes(context.order_status)
              : ['price_rejected', 'return_scheduled', 'returning'].includes(context.order_status)
            return <article className="task-card" key={task.id}><div className="toolbar"><strong>Sipariş #{context.order_id} · {label(context.appointment_type)}</strong><span className="badge">{label(task.status)}</span></div><p>{dateLabel(context.starts_at)}<br /><strong>{context.address.recipient_name}</strong><br />{context.address.address_line}<br />{context.address.neighborhood}, {context.address.district_name}</p><a href={`tel:${context.address.recipient_phone}`}>{context.address.recipient_phone}</a>
              <div className="toolbar task-actions">{task.status === 'assigned' && pickup && <button disabled={!!busy || context.order_status !== 'pickup_scheduled'} onClick={() => void act(`start-${task.id}`, () => patch(`/api/transport-tasks/${task.id}/status`, { status: 'in_progress' }), 'Alım görevi başlatıldı.')}>Alımı başlat</button>}
                {task.status === 'assigned' && canRecordHandoff && openOrderStages && <button disabled={!!busy} onClick={() => void act(`start-${task.id}`, () => patch(`/api/transport-tasks/${task.id}/status`, { status: 'in_progress' }), `${handoffName} görevi başlatıldı.`)}>{delivery ? 'Teslimatı başlat' : 'Geri teslimi başlat'}</button>}
                {task.status === 'in_progress' && canRecordHandoff && <button disabled={!!busy} onClick={() => void act(`complete-${task.id}`, () => patch(`/api/transport-tasks/${task.id}/status`, { status: 'completed' }), 'Kurye görevi tamamlandı. Müşteri teslim onayı bekleniyor.')}>{handoffName} görevini tamamla</button>}
                {task.status === 'in_progress' && pickup && canComplete && <button disabled={!!busy || context.order_status !== 'pickup_scheduled'} onClick={() => void act(`complete-${task.id}`, () => post(`/api/transport-tasks/${task.id}/complete-pickup`), 'Halılar teslim alındı. Müşteri siparişi güncellendi.')}>Halıları teslim aldım</button>}</div>
              {task.status === 'assigned' && pickup && context.order_status === 'pending' && <p>Firma siparişi alıma planlamalı.</p>}
              {task.status === 'completed' && !pickup && openOrderStages && <p>Müşteri teslim onayı bekleniyor.</p>}
            </article>
          })}</div></section>
          {dispatch && <section className="content-card"><h2>Araçlar</h2><div className="table-wrap"><table><thead><tr><th>Plaka</th><th>Model</th><th>Kapasite</th><th>Durum</th></tr></thead><tbody>{data.vehicles.map(item => <tr key={item.id}><td>{item.license_plate}</td><td>{item.model || '—'}</td><td>{item.capacity_sqm || '—'} m²</td><td><select aria-label={`${item.license_plate} durumu`} value={item.status} disabled={!!busy} onChange={event => void act(`vehicle-${item.id}`, () => patch(`/api/vehicles/${item.id}`, { status: event.target.value }), 'Araç durumu güncellendi.')}>{['active', 'maintenance', 'inactive'].map(value => <option key={value} value={value}>{label(value)}</option>)}</select></td></tr>)}</tbody></table></div>
            <form className="demo-form" onSubmit={event => submit(event, 'vehicle-add', async () => { await post(`/api/vehicles/vendor/${vendorId}`, { license_plate: plate, model: model || null }); setPlate(''); setModel('') }, 'Araç eklendi.')}><label>Plaka<input required value={plate} onChange={event => setPlate(event.target.value)} placeholder="34 ABC 123" /></label><label>Model<input value={model} onChange={event => setModel(event.target.value)} placeholder="Servis aracı" /></label><button disabled={!!busy}>Araç ekle</button></form></section>}
        </>}
      </>}
    </main>
  </div>
}
