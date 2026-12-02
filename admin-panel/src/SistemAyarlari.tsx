import { useState } from 'react'

type Sekme = 'Genel Ayarlar' | 'Rol ve Yetkiler' | 'Sistem Parametreleri'

type Rol = {
  ad: string
  aciklama: string
  yetkiler: string[]
}

const roller: Rol[] = [
  {
    ad: 'Super Admin',
    aciklama: 'Platformun tüm yönetim işlemlerine erişebilir.',
    yetkiler: ['Firma Yönetimi', 'Kullanıcı Yönetimi', 'Siparişler',
      'Ödemeler', 'İçerik Yönetimi', 'Raporlar', 'Sistem Ayarları'],
  },
  {
    ad: 'Admin',
    aciklama: 'Platformun günlük operasyonlarını takip eder.',
    yetkiler: ['Firma Yönetimi', 'Kullanıcı Yönetimi',
      'Siparişler', 'Şikâyetler ve Yorumlar', 'Raporlar'],
  },
  {
    ad: 'Firma Sahibi',
    aciklama: 'Yalnızca kendi firmasının yönetim panelini kullanır.',
    yetkiler: ['Firma Siparişleri', 'Randevular',
      'Personel', 'Firma Finansları'],
  },
  {
    ad: 'Müşteri',
    aciklama: 'Kendi hesabını ve siparişlerini yönetir.',
    yetkiler: ['Kendi Siparişleri', 'Adresler', 'Ödemeler'],
  },
]

function SistemAyarlari() {
  const [sekme, setSekme] = useState<Sekme>('Genel Ayarlar')

  const [platformAdi, setPlatformAdi] =
    useState('Akıllı Halı Yıkama Hizmet Platformu')
  const [destekEmail, setDestekEmail] =
    useState('destek@example.com')

  const [komisyonOrani, setKomisyonOrani] = useState('10')
  const [minimumSiparis, setMinimumSiparis] = useState('250')
  const [bakimModu, setBakimModu] = useState(false)
  const [mesaj, setMesaj] = useState('')

  const kaydet = () => {
    if (sekme === 'Genel Ayarlar') {
      if (!platformAdi.trim() || !destekEmail.trim()) {
        setMesaj('Platform adı ve destek e-postası boş bırakılamaz.')
        return
      }
    }

    if (sekme === 'Sistem Parametreleri') {
      const komisyon = Number(komisyonOrani)
      const minimum = Number(minimumSiparis)

      if (
        !Number.isFinite(komisyon) ||
        komisyon < 0 ||
        komisyon > 100 ||
        !Number.isFinite(minimum) ||
        minimum < 0 ||
        komisyonOrani.trim() === '' ||
        minimumSiparis.trim() === ''
      ) {
        setMesaj('Geçerli komisyon oranı ve minimum sipariş tutarı girin.')
        return
      }
    }

    setMesaj('Demo ayarları güncellendi. Backend bağlantısı henüz yok.')
  }

  const inputStili = {
    width: '100%',
    padding: 12,
    border: '1px solid #cbd5e1',
    borderRadius: 8,
    marginTop: 6,
    marginBottom: 18,
    maxWidth: 450,
  }

  const sekmeler: Sekme[] = [
    'Genel Ayarlar',
    'Rol ve Yetkiler',
    'Sistem Parametreleri',
  ]

  return (
    <section className="content-card">
      <h2>Sistem Ayarları ve Yetkilendirme</h2>

      <p>
        Platformun genel bilgilerini, kullanıcı rollerini ve
        sistem parametrelerini görüntüleyebilirsiniz.
      </p>

      <p>
        <strong>Demo:</strong> Ayarlar yalnızca bu sayfada tutulur.
        Gerçek yetkilendirme ve sistem değişiklikleri yapılmaz.
      </p>

      <div style={{
        display: 'flex',
        gap: 10,
        flexWrap: 'wrap',
        marginBottom: 25,
      }}>
        {sekmeler.map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => {
              setSekme(item)
              setMesaj('')
            }}
            style={{
              padding: '11px 16px',
              borderRadius: 8,
              border: 'none',
              cursor: 'pointer',
              background: sekme === item ? '#2563eb' : '#e2e8f0',
              color: sekme === item ? 'white' : '#334155',
            }}
          >
            {item}
          </button>
        ))}
      </div>

      {sekme === 'Genel Ayarlar' && (
        <div>
          <h3>Platform Bilgileri</h3>

          <label htmlFor="platform-adi">Platform Adı</label>
          <br />
          <input
            id="platform-adi"
            value={platformAdi}
            onChange={(e) => setPlatformAdi(e.target.value)}
            style={inputStili}
          />

          <br />
          <label htmlFor="destek-email">Destek E-postası</label>
          <br />
          <input
            id="destek-email"
            type="email"
            value={destekEmail}
            onChange={(e) => setDestekEmail(e.target.value)}
            style={inputStili}
          />

          <br />
          <button type="button" onClick={kaydet}>
            Ayarları Kaydet
          </button>
        </div>
      )}

      {sekme === 'Rol ve Yetkiler' && (
        <div>
          <h3>Kullanıcı Rolleri</h3>
          <p>
            Aşağıdaki roller örnek olarak gösterilmektedir.
            Gerçek erişim kontrolü backend'de uygulanmalıdır.
          </p>

          <div style={{ overflowX: 'auto' }}>
            <table style={{
              width: '100%',
              borderCollapse: 'collapse',
              textAlign: 'left',
            }}>
              <thead>
                <tr>
                  <th style={{ padding: 12 }}>Rol</th>
                  <th style={{ padding: 12 }}>Açıklama</th>
                  <th style={{ padding: 12 }}>Örnek Yetkiler</th>
                </tr>
              </thead>
              <tbody>
                {roller.map((rol) => (
                  <tr key={rol.ad}>
                    <td style={{
                      padding: 12,
                      borderTop: '1px solid #e2e8f0',
                      fontWeight: 600,
                    }}>
                      {rol.ad}
                    </td>
                    <td style={{
                      padding: 12,
                      borderTop: '1px solid #e2e8f0',
                    }}>
                      {rol.aciklama}
                    </td>
                    <td style={{
                      padding: 12,
                      borderTop: '1px solid #e2e8f0',
                    }}>
                      {rol.yetkiler.join(', ')}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {sekme === 'Sistem Parametreleri' && (
        <div>
          <h3>Platform Parametreleri</h3>

          <label htmlFor="komisyon">Örnek Komisyon Oranı (%)</label>
          <br />
          <input
            id="komisyon"
            type="number"
            min="0"
            max="100"
            value={komisyonOrani}
            onChange={(e) => setKomisyonOrani(e.target.value)}
            style={inputStili}
          />

          <br />
          <label htmlFor="minimum-siparis">
            Örnek Minimum Sipariş Tutarı (₺)
          </label>
          <br />
          <input
            id="minimum-siparis"
            type="number"
            min="0"
            value={minimumSiparis}
            onChange={(e) => setMinimumSiparis(e.target.value)}
            style={inputStili}
          />

          <br />
          <label style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <input
              type="checkbox"
              checked={bakimModu}
              onChange={(e) => setBakimModu(e.target.checked)}
            />
            Bakım Modu (Demo)
          </label>

          <p>
            Bu ayarlar diğer ekranları henüz etkilemez.
            Komisyon ve minimum sipariş değerleri örnektir.
          </p>

          <button type="button" onClick={kaydet}>
            Parametreleri Kaydet
          </button>
        </div>
      )}

      {mesaj && (
        <p role="status" style={{
          marginTop: 20,
          color: mesaj.startsWith('Demo') ? '#166534' : '#991b1b',
          fontWeight: 600,
        }}>
          {mesaj}
        </p>
      )}
    </section>
  )
}

export default SistemAyarlari