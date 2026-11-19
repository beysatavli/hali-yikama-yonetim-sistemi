import { useEffect, useState, type FormEvent } from 'react'
import { request } from './api'
import { damageTypes, type StainType } from './evidenceObservationsData'

const severities = { light: 'Hafif', medium: 'Orta', heavy: 'Yoğun', unknown: 'Bilinmiyor' }

export default function ObservationForm({ token, busy, save }: {
  token: string; busy: boolean; save: (kind: 'stains' | 'damages', body: Record<string, unknown>) => Promise<void>
}) {
  const [kind, setKind] = useState<'stains' | 'damages'>('stains')
  const [stainTypes, setStainTypes] = useState<StainType[]>([])
  const [typeId, setTypeId] = useState('')
  const [error, setError] = useState('')
  const selected = stainTypes.find(type => String(type.id) === typeId)

  useEffect(() => {
    let active = true
    request<StainType[]>('/api/evidence/stain-types', token)
      .then(rows => { if (active) setStainTypes(rows) })
      .catch(() => { if (active) setError('Leke türleri yüklenemedi. Kanıt bölümünü yeniden açın.') })
    return () => { active = false }
  }, [token])

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const description = String(fields.get('description') || '').trim()
    const customName = String(fields.get('name') || '').trim()
    if ((kind === 'damages' && !description) || (kind === 'stains' && selected?.requires_description && !customName)) {
      setError(kind === 'stains' ? 'Leke adını yazın.' : 'Hasarı açıklayın.')
      return
    }
    setError('')
    void save(kind, {
      ...(kind === 'stains' ? { stain_type_id: Number(typeId), quantity: Number(fields.get('quantity')), custom_type_name: customName || null }
        : { damage_type: fields.get('damage_type') }),
      severity: fields.get('severity') || null,
      description: description || null,
      position_description: String(fields.get('position') || '').trim() || null,
    })
  }

  return <form onSubmit={submit}>
    <fieldset className="facility-fieldset" disabled={busy}><legend>Leke veya hasar kaydet</legend>
      <div className="demo-form">
        <label>Kayıt türü<select value={kind} onChange={event => setKind(event.target.value as typeof kind)}>
          <option value="stains">Leke</option><option value="damages">Hasar</option>
        </select></label>
        {kind === 'stains' ? <>
          <label>Leke türü<select required value={typeId} onChange={event => setTypeId(event.target.value)}>
            <option value="">Tür seçin</option>{stainTypes.map(type => <option key={type.id} value={type.id}>{type.name}</option>)}
          </select></label>
          <label>Adet<input name="quantity" type="number" required min="1" max="999999" step="1" defaultValue="1" /></label>
          {selected?.requires_description && <label>Leke adı<input name="name" required maxLength={150} /></label>}
        </> : <label>Hasar türü<select name="damage_type" required defaultValue="">
          <option value="">Tür seçin</option>{Object.entries(damageTypes).map(([code, name]) => <option key={code} value={code}>{name}</option>)}
        </select></label>}
        <label>Yoğunluk<select name="severity" defaultValue=""><option value="">Belirtilmedi</option>
          {Object.entries(severities).map(([code, name]) => <option key={code} value={code}>{name}</option>)}
        </select></label>
        <label>Konum<input name="position" maxLength={2000} /></label>
        <label>Açıklama<input name="description" required={kind === 'damages'} maxLength={4000} /></label>
        <button disabled={kind === 'stains' && stainTypes.length === 0}>Kaydı ekle</button>
      </div>
    </fieldset>
    {error && <p role="alert">{error}</p>}
  </form>
}
