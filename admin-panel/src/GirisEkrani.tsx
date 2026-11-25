import { useState, type FormEvent } from 'react'
import { API_URL } from './api'

export default function GirisEkrani({ onLogin }: { onLogin: (token: string) => void }) {
  const [telefon, setTelefon] = useState('')
  const [sifre, setSifre] = useState('')
  const [hata, setHata] = useState('')
  const [bekliyor, setBekliyor] = useState(false)
  async function giris(event: FormEvent) {
    event.preventDefault(); setHata(''); setBekliyor(true)
    try {
      const response = await fetch(`${API_URL}/api/auth/login`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ phone_number: telefon.trim(), password: sifre }),
      })
      if (!response.ok) throw new Error(response.status === 401 ? 'Telefon numarası veya şifre hatalı.' : 'Giriş tamamlanamadı.')
      const data = await response.json()
      if (!data.access_token || !Array.isArray(data.user?.roles) ||
          !data.user.roles.some((role: string) => ['admin', 'super_admin'].includes(role))) {
        throw new Error('Bu hesap merkezi admin paneline erişemez.')
      }
      onLogin(data.access_token)
    } catch (error) { setHata(error instanceof Error ? error.message : 'Giriş yapılamadı.') }
    finally { setBekliyor(false) }
  }
  return <main style={{ maxWidth: 420, margin: '10vh auto', padding: 24 }}>
    <h1>Merkezi Admin Paneli</h1>
    <form onSubmit={giris}><fieldset disabled={bekliyor} style={{ border: 0, display: 'grid', gap: 16 }}>
      <label>Telefon Numarası<input required type="tel" autoComplete="username" value={telefon} onChange={(e) => setTelefon(e.target.value)} /></label>
      <label>Şifre<input required type="password" autoComplete="current-password" value={sifre} onChange={(e) => setSifre(e.target.value)} /></label>
      {hata && <p role="alert">{hata}</p>}
      <button>{bekliyor ? 'Giriş yapılıyor...' : 'Giriş Yap'}</button>
    </fieldset></form>
  </main>
}
