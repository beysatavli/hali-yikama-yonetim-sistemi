import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { ApiError, api } from './pricingApi'
import QrCapture from './QrCapture'

type TaskStatus = 'assigned' | 'in_progress' | 'completed' | 'cancelled'
type Task = { id: number; appointment_id: number; vendor_id: number; staff_id: number; status: TaskStatus }
type Membership = { id: number; vendor_id: number; is_active: boolean; left_at: string | null;
  roles: { role_code: string; revoked_at: string | null }[] }
type Context = {
  order_number: string; appointment_type: 'pickup' | 'delivery' | 'return'; starts_at: string; ends_at: string
  order_item_count: number; can_record_return: boolean; can_record_delivery: boolean
  address: { address_line: string; neighborhood: string; district_name: string; city_name: string }
}
type Confirmation = { id: number; order_item_id: number }
type TaskDetail = { context: Context; confirmations: Confirmation[] }

const statusLabels: Record<TaskStatus, string> = {
  assigned: 'Atandı', in_progress: 'Devam ediyor', completed: 'Tamamlandı', cancelled: 'İptal edildi',
}
const taskPriority: Record<TaskStatus, number> = { in_progress: 0, assigned: 1, completed: 2, cancelled: 3 }
const typeLabels = { pickup: 'Alım', delivery: 'Teslimat', return: 'Geri teslim' }
const timeLabel = (value: string) => new Date(value).toLocaleString('tr-TR', { timeZone: 'Europe/Istanbul' })
const taskPath = (id: number) => '/api/transport-tasks/' + id
const errorMessage = (error: unknown) => error instanceof Error ? error.message : 'Görev işlemi tamamlanamadı.'

async function readPages<T>(path: string, token: string, include: (item: T) => boolean = () => true) {
  const items: T[] = []
  const limit = 100
  for (let offset = 0; ; offset += limit) {
    const page = await api<T[]>(path + '?offset=' + offset + '&limit=' + limit, token)
    items.push(...page.filter(include))
    if (page.length < limit) return items
  }
}

async function loadMyTasks(token: string) {
  const memberships = await readPages<Membership>('/api/vendor-staff/me', token)
  const active = memberships.filter((item) => item.is_active && item.left_at === null &&
    item.roles.some((role) => role.role_code === 'courier' && role.revoked_at === null))

  const taskGroups = await Promise.all(active.map(async (membership) => {
    try {
      return await readPages<Task>('/api/transport-tasks/vendor/' + membership.vendor_id, token,
        (task) => task.staff_id === membership.id)
    } catch (error) {
      if (error instanceof ApiError && [403, 404].includes(error.status)) return []
      throw error
    }
  }))
  return taskGroups.flat().sort((a, b) => taskPriority[a.status] - taskPriority[b.status] || b.id - a.id)
}

async function loadTaskDetail(token: string, taskId: number): Promise<TaskDetail> {
  const path = taskPath(taskId)
  const context = await api<Context>(path + '/context', token)
  const confirmations = context.appointment_type === 'pickup' ? [] :
    await api<Confirmation[]>(path + '/delivery-confirmations', token)
  return { context, confirmations }
}

function CourierTask({ task, token, onTaskChange }: { task: Task; token: string; onTaskChange: (task: Task) => void }) {
  const [detail, setDetail] = useState<TaskDetail>()
  const [loadError, setLoadError] = useState('')
  const [revision, setRevision] = useState(0)
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    loadTaskDetail(token, task.id).then(
      (result) => { if (active) { setDetail(result); setLoadError('') } },
      (failure: unknown) => { if (active) setLoadError(errorMessage(failure)) },
    )
    return () => { active = false }
  }, [token, task.id, revision])

  const readCode = useCallback((value: string) => { setCode(value); setError('') }, [])

  async function doAction(operation: () => Promise<void>) {
    if (busy) return
    setError('')
    setBusy(true)
    try {
      await operation()
    } catch (failure) {
      setError(errorMessage(failure))
    } finally {
      setBusy(false)
    }
  }

  async function changeStatus(status: 'in_progress' | 'completed') {
    await doAction(async () => {
      const path = taskPath(task.id)
      const updated = status === 'completed' && detail?.context.appointment_type === 'pickup' ?
        await api<Task>(path + '/complete-pickup', token, 'POST') :
        await api<Task>(path + '/status', token, 'PATCH', { status })
      onTaskChange(updated)
    })
  }

  async function confirm(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const payload = code.trim()
    if (!payload.startsWith('hali-yikama:delivery-qr:') || payload.length > 2048) {
      setError('Müşterinin teslim QR kodunu girin.')
      return
    }
    await doAction(async () => {
      const proof = await api<Confirmation>(taskPath(task.id) + '/delivery-confirmations', token, 'POST', { qr_payload: payload })
      setDetail((current) => current && ({
        ...current, confirmations: [...current.confirmations.filter((item) => item.id !== proof.id), proof],
      }))
      setCode('')
    })
  }

  if (loadError) return <section className="content-card">
    <p role="alert">{loadError}</p><button onClick={() => { setLoadError(''); setRevision((value) => value + 1) }}>Tekrar Dene</button>
  </section>
  if (!detail) return <p role="status">Görev ayrıntısı yükleniyor…</p>
  const { context, confirmations } = detail
  const pickup = context.appointment_type === 'pickup'
  const canRecord = context.can_record_delivery || context.can_record_return
  const complete = pickup || (canRecord && context.order_item_count > 0 && confirmations.length >= context.order_item_count)

  return <section className="content-card courier-task">
    <h2>{typeLabels[context.appointment_type]} · {context.order_number}</h2>
    <p>{statusLabels[task.status]} · {timeLabel(context.starts_at)} – {timeLabel(context.ends_at)}</p>
    <p>{[context.address.address_line, context.address.neighborhood, context.address.district_name, context.address.city_name]
      .filter(Boolean).join(', ')}</p>
    {task.status === 'assigned' && <button disabled={busy} onClick={() => void changeStatus('in_progress')}>Görevi Başlat</button>}
    {task.status === 'in_progress' && canRecord && <form onSubmit={confirm}>
      <p role="status">{confirmations.length} / {context.order_item_count} halı için QR onayı kaydedildi.</p>
      {!complete && <>
        <label>Teslim QR kodu
          <textarea value={code} maxLength={2048} autoComplete="off" spellCheck={false}
            onChange={(event) => setCode(event.target.value)} />
        </label>
        <QrCapture onRead={readCode} />
        <button type="submit" disabled={busy || !code.trim()}>QR Onayını Kaydet</button>
      </>}
    </form>}
    {task.status === 'in_progress' && (pickup || canRecord) && <button disabled={busy || !complete}
      onClick={() => void changeStatus('completed')}>{pickup ? 'Halıları Teslim Aldım' : 'Görevi Tamamla'}</button>}
    {error && <p role="alert">{error}</p>}
  </section>
}

export default function KuryeGorevleri({ token }: { token: string }) {
  const [tasks, setTasks] = useState<Task[]>()
  const [selected, setSelected] = useState<number | null>(null)
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)

  useEffect(() => {
    let active = true
    loadMyTasks(token).then(
      (result) => { if (active) setTasks(result) },
      (failure: unknown) => { if (active) setError(errorMessage(failure)) },
    )
    return () => { active = false }
  }, [token, revision])

  const current = tasks?.find((task) => task.id === selected)
  function reload() {
    setTasks(undefined)
    setError('')
    setRevision((value) => value + 1)
  }

  return <>
    <section className="content-card courier-task">
      <h2>Görevlerim</h2>
      <button onClick={reload}>Yenile</button>
      {error ? <p role="alert">{error}</p> : !tasks ? <p role="status">Görevler yükleniyor…</p> :
        tasks.length === 0 ? <p>Atanmış görev bulunamadı.</p> : (
          <ul>{tasks.map((task) => <li key={task.id}>
            <button aria-pressed={selected === task.id} onClick={() => setSelected(task.id)}>
              Görev #{task.id} · {statusLabels[task.status]}
            </button>
          </li>)}</ul>
        )}
    </section>
    {current && <CourierTask key={current.id} task={current} token={token}
      onTaskChange={(updated) => setTasks((rows) => rows?.map((task) => task.id === updated.id ? updated : task))} />}
  </>
}
