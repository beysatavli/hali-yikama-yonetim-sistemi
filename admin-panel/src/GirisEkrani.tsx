import { useState, type FormEvent } from 'react'
import { API_URL } from './api'
import './GirisEkrani.css'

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
  return (
    <main className="admin-login">
      <form className="admin-login-card" onSubmit={giris} aria-labelledby="admin-login-title admin-login-subtitle">
        <h1 id="admin-login-title">Halı Yıkama</h1>
        <h2 id="admin-login-subtitle">Merkezi Admin Paneli</h2>
        <p className="admin-login-intro">Hesabınızla giriş yapın.</p>

        <fieldset disabled={bekliyor}>
          <label htmlFor="admin-login-phone">Telefon Numarası</label>
          <input
            id="admin-login-phone"
            required
            type="tel"
            autoComplete="username"
            placeholder="Telefon numaranız"
            value={telefon}
            onChange={(e) => setTelefon(e.target.value)}
          />
          <label htmlFor="admin-login-password">Şifre</label>
          <input
            id="admin-login-password"
            required
            type="password"
            autoComplete="current-password"
            placeholder="Şifreniz"
            value={sifre}
            onChange={(e) => setSifre(e.target.value)}
          />
          {hata && <p className="admin-login-error" role="alert">{hata}</p>}
          <button type="submit">{bekliyor ? 'Giriş yapılıyor...' : 'Giriş Yap'}</button>
        </fieldset>
      </form>
    </main>
  )
}
