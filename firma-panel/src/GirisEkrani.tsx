import { useState, type FormEvent } from 'react'
import { API_URL } from './api'

export type GirisKullanicisi = {
  id: number
  full_name: string
  phone_number: string
  email: string | null
  roles: string[]
}

type GirisYaniti = {
  access_token: string
  token_type: string
  user: GirisKullanicisi
}

type GirisEkraniProps = {
  onGirisBasarili: (veri: GirisYaniti) => void
}

function GirisEkrani({ onGirisBasarili }: GirisEkraniProps) {
  const [telefon, setTelefon] = useState('')
  const [sifre, setSifre] = useState('')
  const [hata, setHata] = useState('')
  const [yukleniyor, setYukleniyor] = useState(false)

  const girisYap = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setHata('')

    if (!telefon.trim() || !sifre) {
      setHata('Telefon numarası ve şifre gereklidir.')
      return
    }

    setYukleniyor(true)

    try {
      const yanit = await fetch(
        `${API_URL}/api/auth/login`,
        {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
          },
          body: JSON.stringify({
            phone_number: telefon.trim(),
            password: sifre,
          }),
        }
      )

      if (!yanit.ok) {
        if (yanit.status === 401) {
          throw new Error('Telefon numarası veya şifre hatalı.')
        }

        if (yanit.status === 422) {
          throw new Error(
            'Giriş bilgileri backend doğrulamasından geçmedi.'
          )
        }

        throw new Error(
          `Giriş başarısız. HTTP hata kodu: ${yanit.status}`
        )
      }

      const veri: GirisYaniti = await yanit.json()

      if (!veri.access_token || !veri.user) {
        throw new Error('Backend geçerli bir giriş yanıtı döndürmedi.')
      }

      const firmaRolleri = [
        'vendor_owner',
        'vendor_manager',
        'operations_staff',
        'courier',
        'quality_control',
      ]

      const yetkili = veri.user.roles.some((rol) =>
        firmaRolleri.includes(rol)
      )

      if (!yetkili) {
        throw new Error(
          'Bu kullanıcı firma yönetim paneline erişim yetkisine sahip değil.'
        )
      }

      onGirisBasarili(veri)
    } catch (error) {
      if (error instanceof TypeError) {
        setHata(
          'Backend sunucusuna bağlanılamadı. Sunucunun çalıştığını ve CORS ayarlarını kontrol edin.'
        )
      } else {
        setHata(
          error instanceof Error
            ? error.message
            : 'Giriş sırasında bilinmeyen bir hata oluştu.'
        )
      }
    } finally {
      setYukleniyor(false)
    }
  }

  return (
    <div
      style={{
        minHeight: '100vh',
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        background: '#f0fdfa',
        padding: 20,
      }}
    >
      <form
        onSubmit={girisYap}
        style={{
          width: '100%',
          maxWidth: 400,
          padding: 35,
          background: '#ffffff',
          borderRadius: 16,
          boxShadow: '0 8px 30px rgba(0,0,0,0.08)',
          boxSizing: 'border-box',
        }}
      >
        <h1 style={{ color: '#0f3d3e', marginBottom: 8 }}>
          Halı Yıkama
        </h1>

        <h2 style={{ color: '#00897b', fontSize: 20 }}>
          Firma Yönetim Paneli
        </h2>

        <p style={{ color: '#64748b', marginBottom: 30 }}>
          Hesabınızla giriş yapın.
        </p>

        <label htmlFor="telefon">
          Telefon Numarası
        </label>

        <input
          id="telefon"
          type="tel"
          autoComplete="tel"
          value={telefon}
          onChange={(e) => setTelefon(e.target.value)}
          placeholder="Telefon numaranız"
          required
          style={{
            width: '100%',
            padding: 12,
            marginTop: 8,
            marginBottom: 20,
            border: '1px solid #cbd5e1',
            borderRadius: 8,
            boxSizing: 'border-box',
          }}
        />

        <label htmlFor="sifre">
          Şifre
        </label>

        <input
          id="sifre"
          type="password"
          autoComplete="current-password"
          value={sifre}
          onChange={(e) => setSifre(e.target.value)}
          placeholder="Şifreniz"
          required
          style={{
            width: '100%',
            padding: 12,
            marginTop: 8,
            marginBottom: 20,
            border: '1px solid #cbd5e1',
            borderRadius: 8,
            boxSizing: 'border-box',
          }}
        />

        {hata && (
          <p
            role="alert"
            style={{
              color: '#b91c1c',
              background: '#fef2f2',
              padding: 12,
              borderRadius: 8,
              marginBottom: 18,
            }}
          >
            {hata}
          </p>
        )}

        <button
          type="submit"
          disabled={yukleniyor}
          style={{
            width: '100%',
            padding: 13,
            background: '#00897b',
            color: 'white',
            border: 'none',
            borderRadius: 8,
            fontWeight: 600,
            cursor: yukleniyor ? 'wait' : 'pointer',
            opacity: yukleniyor ? 0.7 : 1,
          }}
        >
          {yukleniyor ? 'Giriş yapılıyor...' : 'Giriş Yap'}
        </button>

        <p
          style={{
            color: '#64748b',
            fontSize: 12,
            marginTop: 22,
            textAlign: 'center',
          }}
        >
          Giriş işlemi FastAPI backend üzerinden doğrulanır.
        </p>
      </form>
    </div>
  )
}

export default GirisEkrani
