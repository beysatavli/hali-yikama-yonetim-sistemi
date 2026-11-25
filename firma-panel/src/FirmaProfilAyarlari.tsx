import { useEffect, useState, type FormEvent } from 'react'
import { api } from './pricingApi'

type Profil = { company_name: string; phone_number: string; email: string | null; description: string | null }

export default function FirmaProfilAyarlari({ token, vendorId, onSaved }: {
  token: string; vendorId: number; onSaved: (name: string) => void
}) {
  const [profil, setProfil] = useState<Profil | null>(null)
  const [hata, setHata] = useState('')
  const [mesaj, setMesaj] = useState('')
  const [kaydediliyor, setKaydediliyor] = useState(false)
  useEffect(() => {
    let iptal = false
    api<Profil>(`/api/vendors/${vendorId}`, token)
      .then((veri) => { if (!iptal) setProfil(veri) })
      .catch((error: unknown) => { if (!iptal) setHata(error instanceof Error ? error.message : 'Firma bilgileri alınamadı.') })
    return () => { iptal = true }
  }, [token, vendorId])

  async function kaydet(event: FormEvent) {
    event.preventDefault()
    if (!profil) return
    setHata(''); setMesaj(''); setKaydediliyor(true)
    try {
      const veri = await api<Profil>(`/api/vendors/${vendorId}/profile`, token, 'PATCH', {
        company_name: profil.company_name.trim(), phone_number: profil.phone_number.trim(),
        email: profil.email?.trim() || null, description: profil.description?.trim() || null,
      })
      setProfil(veri); onSaved(veri.company_name)
      setMesaj('Firma bilgileri kaydedildi.')
    } catch (error) {
      setHata(error instanceof Error ? error.message : 'Firma bilgileri kaydedilemedi.')
    } finally { setKaydediliyor(false) }
  }

  return <section className="content-card">
    <h2>Kayıtlı Firma Bilgileri</h2>
    <p>Firma adı, telefon, e-posta ve açıklama kaydedilir. Hizmet bölgeleri ve ücretlerini Halı ve Fiyat Yönetimi bölümünden düzenleyebilirsiniz.</p>
    {hata && <p role="alert">{hata}</p>}{mesaj && <p role="status">{mesaj}</p>}
    {!profil && !hata && <p role="status">Firma bilgileri yükleniyor...</p>}
    {profil && <form onSubmit={kaydet}><fieldset disabled={kaydediliyor} style={{ border: 0, display: 'grid', gap: 12 }}>
      <label>Firma adı<input required minLength={2} maxLength={150} value={profil.company_name}
        onChange={(e) => { setMesaj(''); setProfil({ ...profil, company_name: e.target.value }) }} /></label>
      <label>Firma telefonu<input required type="tel" maxLength={20} value={profil.phone_number}
        onChange={(e) => { setMesaj(''); setProfil({ ...profil, phone_number: e.target.value }) }} /></label>
      <label>Firma e-postası<input type="email" maxLength={254} value={profil.email ?? ''}
        onChange={(e) => { setMesaj(''); setProfil({ ...profil, email: e.target.value }) }} /></label>
      <label>Firma açıklaması<textarea value={profil.description ?? ''}
        onChange={(e) => { setMesaj(''); setProfil({ ...profil, description: e.target.value }) }} /></label>
      <button>{kaydediliyor ? 'Kaydediliyor...' : 'Firma Bilgilerini Kaydet'}</button>
    </fieldset></form>}
  </section>
}
