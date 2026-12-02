import { useState } from 'react'

type Arac = {
  id: number
  plaka: string
  model: string
  durum: 'Müsait' | 'Görevde' | 'Bakımda'
}

type Gorev = {
  id: number
  siparisNo: number
  musteri: string
  adres: string
  tarih: string
  saat: string
  tur: 'Alım' | 'Teslimat'
  personelId: number | null
  aracId: number | null
  durum: 'Planlandı' | 'Yolda' | 'Tamamlandı' | 'İptal Edildi'
}

const ornekAraclar: Arac[] = [
  {
    id: 1,
    plaka: '34 ABC 123',
    model: 'Ford Transit',
    durum: 'Müsait',
  },
  {
    id: 2,
    plaka: '34 XYZ 456',
    model: 'Fiat Doblo',
    durum: 'Müsait',
  },
]

const ornekPersoneller = [
  { id: 1, ad: 'Ahmet Yılmaz' },
  { id: 2, ad: 'Mehmet Demir' },
]

const ornekGorevler: Gorev[] = [
  {
    id: 1,
    siparisNo: 1001,
    musteri: 'Ayşe Yılmaz',
    adres: 'Ataşehir, İstanbul',
    tarih: '2026-10-20',
    saat: '10:00',
    tur: 'Alım',
    personelId: 2,
    aracId: 1,
    durum: 'Planlandı',
  },
]

const bosGorevForm = {
  siparisNo: '',
  musteri: '',
  adres: '',
  tarih: '',
  saat: '',
  tur: 'Alım' as Gorev['tur'],
  personelId: '',
  aracId: '',
}

function AracTeslimatYonetimi() {
  const [sekme, setSekme] =
    useState<'Araç Yönetimi' | 'Alım/Teslimat Görevleri'>(
      'Araç Yönetimi'
    )

  const [araclar, setAraclar] = useState<Arac[]>(ornekAraclar)
  const [gorevler, setGorevler] = useState<Gorev[]>(ornekGorevler)

  const [arama, setArama] = useState('')
  const [aracFormAcik, setAracFormAcik] = useState(false)
  const [gorevFormAcik, setGorevFormAcik] = useState(false)

  const [duzenlenenAracId, setDuzenlenenAracId] =
    useState<number | null>(null)
  const [plaka, setPlaka] = useState('')
  const [model, setModel] = useState('')
  const [aracDurumu, setAracDurumu] =
    useState<Arac['durum']>('Müsait')

  const [gorevForm, setGorevForm] = useState({ ...bosGorevForm })
  const [formHatasi, setFormHatasi] = useState('')

  const inputStili = {
    width: '100%',
    padding: 11,
    border: '1px solid #cbd5e1',
    borderRadius: 8,
    marginTop: 6,
    marginBottom: 15,
    fontFamily: 'inherit',
  }

  const hucreStili = {
    padding: 12,
    borderBottom: '1px solid #e2e8f0',
    textAlign: 'left' as const,
  }

  const aracEkle = () => {
    setDuzenlenenAracId(null)
    setPlaka('')
    setModel('')
    setAracDurumu('Müsait')
    setFormHatasi('')
    setAracFormAcik(true)
  }

  const aracDuzenle = (arac: Arac) => {
    setDuzenlenenAracId(arac.id)
    setPlaka(arac.plaka)
    setModel(arac.model)
    setAracDurumu(arac.durum)
    setFormHatasi('')
    setAracFormAcik(true)
  }

  const aracKaydet = () => {
    if (!plaka.trim() || !model.trim()) {
      setFormHatasi('Plaka ve model bilgilerini doldurun.')
      return
    }

    if (
      araclar.some(
        (a) =>
          a.id !== duzenlenenAracId &&
          a.plaka.toLocaleUpperCase('tr-TR') ===
            plaka.trim().toLocaleUpperCase('tr-TR')
      )
    ) {
      setFormHatasi('Bu plakayla kayıtlı başka bir araç var.')
      return
    }

    setAraclar((onceki) => {
      if (duzenlenenAracId !== null) {
        return onceki.map((a) =>
          a.id === duzenlenenAracId
            ? {
                ...a,
                plaka: plaka.trim(),
                model: model.trim(),
                durum: aracDurumu,
              }
            : a
        )
      }

      return [
        ...onceki,
        {
          id: Math.max(0, ...onceki.map((a) => a.id)) + 1,
          plaka: plaka.trim(),
          model: model.trim(),
          durum: aracDurumu,
        },
      ]
    })

    setAracFormAcik(false)
  }

  const gorevEkle = () => {
    setGorevForm({ ...bosGorevForm })
    setFormHatasi('')
    setGorevFormAcik(true)
  }

  const gorevKaydet = () => {
    const siparisNo = Number(gorevForm.siparisNo)
    const personelId = Number(gorevForm.personelId)
    const aracId = Number(gorevForm.aracId)

    if (
      !Number.isInteger(siparisNo) ||
      siparisNo <= 0 ||
      !gorevForm.musteri.trim() ||
      !gorevForm.adres.trim() ||
      !gorevForm.tarih ||
      !gorevForm.saat ||
      !gorevForm.personelId ||
      !gorevForm.aracId
    ) {
      setFormHatasi('Lütfen bütün alanları doldurun.')
      return
    }

    const secilenArac = araclar.find((a) => a.id === aracId)

    if (!secilenArac || secilenArac.durum === 'Bakımda') {
      setFormHatasi('Bakımda olan bir araca görev atanamaz.')
      return
    }

    const cakisma = gorevler.some(
      (g) =>
        g.tarih === gorevForm.tarih &&
        g.saat === gorevForm.saat &&
        g.durum !== 'İptal Edildi' &&
        g.durum !== 'Tamamlandı' &&
        (g.aracId === aracId || g.personelId === personelId)
    )

    if (cakisma) {
      setFormHatasi(
        'Seçilen saat için personel veya araç başka görevde.'
      )
      return
    }

    setGorevler((onceki) => [
      ...onceki,
      {
        id: Math.max(0, ...onceki.map((g) => g.id)) + 1,
        siparisNo,
        musteri: gorevForm.musteri.trim(),
        adres: gorevForm.adres.trim(),
        tarih: gorevForm.tarih,
        saat: gorevForm.saat,
        tur: gorevForm.tur,
        personelId,
        aracId,
        durum: 'Planlandı',
      },
    ])

    setGorevFormAcik(false)
  }

  const gorevDurumuGuncelle = (
    id: number,
    yeniDurum: Gorev['durum']
  ) => {
    setGorevler((onceki) =>
      onceki.map((g) =>
        g.id === id ? { ...g, durum: yeniDurum } : g
      )
    )
  }

  const filtrelenmisAraclar = araclar.filter((a) =>
    `${a.plaka} ${a.model}`
      .toLocaleLowerCase('tr-TR')
      .includes(arama.toLocaleLowerCase('tr-TR'))
  )

  const filtrelenmisGorevler = gorevler.filter((g) =>
    `${g.siparisNo} ${g.musteri} ${g.adres}`
      .toLocaleLowerCase('tr-TR')
      .includes(arama.toLocaleLowerCase('tr-TR'))
  )

  return (
    <section className="content-card">
      <h2>Araç ve Teslimat Yönetimi</h2>

      <p>
        Firma araçlarını, alım ve teslimat görevlerini
        ve görev atamalarını yönetin.
      </p>

      <p>
        <strong>Demo:</strong> Tüm kayıtlar örnektir.
        İşlemler henüz backend'e kaydedilmiyor.
      </p>

      <div style={{
        display: 'flex',
        gap: 10,
        flexWrap: 'wrap',
        marginBottom: 24,
      }}>
        {(['Araç Yönetimi', 'Alım/Teslimat Görevleri'] as const)
          .map((item) => (
            <button
              key={item}
              type="button"
              onClick={() => {
                setSekme(item)
                setArama('')
              }}
              style={{
                background: sekme === item ? '#00897b' : '#e2e8f0',
                color: sekme === item ? 'white' : '#334155',
                border: 'none',
                padding: '11px 16px',
                borderRadius: 8,
                cursor: 'pointer',
              }}
            >
              {item}
            </button>
          ))}
      </div>

      <div style={{
        display: 'flex',
        flexWrap: 'wrap',
        gap: 12,
        marginBottom: 24,
      }}>
        <input
          value={arama}
          onChange={(e) => setArama(e.target.value)}
          placeholder={
            sekme === 'Araç Yönetimi'
              ? 'Plaka veya model ara...'
              : 'Sipariş, müşteri veya adres ara...'
          }
          style={{
            ...inputStili,
            flex: 1,
            minWidth: 200,
            width: 'auto',
            margin: 0,
          }}
        />

        <button
          type="button"
          onClick={
            sekme === 'Araç Yönetimi' ? aracEkle : gorevEkle
          }
        >
          {sekme === 'Araç Yönetimi'
            ? '+ Yeni Araç'
            : '+ Yeni Görev'}
        </button>
      </div>

      <div style={{ overflowX: 'auto' }}>
        {sekme === 'Araç Yönetimi' ? (
          <table style={{
            width: '100%',
            borderCollapse: 'collapse',
          }}>
            <thead>
              <tr>
                {['Plaka', 'Model', 'Durum', 'İşlemler'].map(
                  (baslik) => (
                    <th key={baslik} style={hucreStili}>
                      {baslik}
                    </th>
                  )
                )}
              </tr>
            </thead>

            <tbody>
              {filtrelenmisAraclar.map((a) => (
                <tr key={a.id}>
                  <td style={hucreStili}>{a.plaka}</td>
                  <td style={hucreStili}>{a.model}</td>
                  <td style={hucreStili}>{a.durum}</td>
                  <td style={hucreStili}>
                    <button
                      type="button"
                      onClick={() => aracDuzenle(a)}
                    >
                      Düzenle
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <table style={{
            width: '100%',
            borderCollapse: 'collapse',
          }}>
            <thead>
              <tr>
                {[
                  'Sipariş',
                  'Müşteri',
                  'Tarih',
                  'Saat',
                  'Tür',
                  'Personel',
                  'Araç',
                  'Durum',
                ].map((baslik) => (
                  <th key={baslik} style={hucreStili}>
                    {baslik}
                  </th>
                ))}
              </tr>
            </thead>

            <tbody>
              {filtrelenmisGorevler.map((g) => (
                <tr key={g.id}>
                  <td style={hucreStili}>#{g.siparisNo}</td>
                  <td style={hucreStili}>{g.musteri}</td>
                  <td style={hucreStili}>
                    {g.tarih}
                  </td>
                  <td style={hucreStili}>{g.saat}</td>
                  <td style={hucreStili}>{g.tur}</td>
                  <td style={hucreStili}>
                    {ornekPersoneller.find(
                      (p) => p.id === g.personelId
                    )?.ad ?? 'Atanmadı'}
                  </td>
                  <td style={hucreStili}>
                    {araclar.find(
                      (a) => a.id === g.aracId
                    )?.plaka ?? 'Atanmadı'}
                  </td>
                  <td style={hucreStili}>
                    <select
                      value={g.durum}
                      onChange={(e) =>
                        gorevDurumuGuncelle(
                          g.id,
                          e.target.value as Gorev['durum']
                        )
                      }
                    >
                      <option value="Planlandı">Planlandı</option>
                      <option value="Yolda">Yolda</option>
                      <option value="Tamamlandı">Tamamlandı</option>
                      <option value="İptal Edildi">
                        İptal Edildi
                      </option>
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {(sekme === 'Araç Yönetimi'
          ? filtrelenmisAraclar.length === 0
          : filtrelenmisGorevler.length === 0) && (
          <p style={{ padding: 20, textAlign: 'center' }}>
            Kayıt bulunamadı.
          </p>
        )}
      </div>

      {aracFormAcik && (
        <div style={{
          position: 'fixed',
          inset: 0,
          background: 'rgba(15,23,42,0.55)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          padding: 20,
          zIndex: 1000,
        }}>
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Araç Formu"
            style={{
              background: 'white',
              borderRadius: 14,
              padding: 28,
              width: '100%',
              maxWidth: 450,
            }}
          >
            <h2>
              {duzenlenenAracId === null
                ? 'Yeni Araç'
                : 'Araç Düzenle'}
            </h2>

            <label htmlFor="arac-plaka">Plaka</label>
            <input
              id="arac-plaka"
              value={plaka}
              onChange={(e) => setPlaka(e.target.value)}
              style={inputStili}
            />

            <label htmlFor="arac-model">Model</label>
            <input
              id="arac-model"
              value={model}
              onChange={(e) => setModel(e.target.value)}
              style={inputStili}
            />

            <label htmlFor="arac-durum">Durum</label>
            <select
              id="arac-durum"
              value={aracDurumu}
              onChange={(e) =>
                setAracDurumu(e.target.value as Arac['durum'])
              }
              style={inputStili}
            >
              <option value="Müsait">Müsait</option>
              <option value="Görevde">Görevde</option>
              <option value="Bakımda">Bakımda</option>
            </select>

            {formHatasi && (
              <p role="alert" style={{ color: '#b91c1c' }}>
                {formHatasi}
              </p>
            )}

            <button type="button" onClick={aracKaydet}>
              Kaydet
            </button>
            {' '}
            <button
              type="button"
              onClick={() => setAracFormAcik(false)}
            >
              İptal
            </button>
          </div>
        </div>
      )}

      {gorevFormAcik && (
        <div style={{
          position: 'fixed',
          inset: 0,
          background: 'rgba(15,23,42,0.55)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          padding: 20,
          zIndex: 1000,
        }}>
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Görev Formu"
            style={{
              background: 'white',
              borderRadius: 14,
              padding: 28,
              width: '100%',
              maxWidth: 480,
              maxHeight: '85vh',
              overflowY: 'auto',
            }}
          >
            <h2>Yeni Alım / Teslimat Görevi</h2>

            <label htmlFor="g-siparis">Sipariş Numarası</label>
            <input
              id="g-siparis"
              type="number"
              min="1"
              value={gorevForm.siparisNo}
              onChange={(e) =>
                setGorevForm({
                  ...gorevForm,
                  siparisNo: e.target.value,
                })
              }
              style={inputStili}
            />

            <label htmlFor="g-musteri">Müşteri</label>
            <input
              id="g-musteri"
              value={gorevForm.musteri}
              onChange={(e) =>
                setGorevForm({
                  ...gorevForm,
                  musteri: e.target.value,
                })
              }
              style={inputStili}
            />

            <label htmlFor="g-adres">Adres</label>
            <textarea
              id="g-adres"
              rows={2}
              value={gorevForm.adres}
              onChange={(e) =>
                setGorevForm({
                  ...gorevForm,
                  adres: e.target.value,
                })
              }
              style={inputStili}
            />

            <label htmlFor="g-tarih">Tarih</label>
            <input
              id="g-tarih"
              type="date"
              value={gorevForm.tarih}
              onChange={(e) =>
                setGorevForm({
                  ...gorevForm,
                  tarih: e.target.value,
                })
              }
              style={inputStili}
            />

            <label htmlFor="g-saat">Saat</label>
            <input
              id="g-saat"
              type="time"
              value={gorevForm.saat}
              onChange={(e) =>
                setGorevForm({
                  ...gorevForm,
                  saat: e.target.value,
                })
              }
              style={inputStili}
            />

            <label htmlFor="g-tur">Görev Türü</label>
            <select
              id="g-tur"
              value={gorevForm.tur}
              onChange={(e) =>
                setGorevForm({
                  ...gorevForm,
                  tur: e.target.value as Gorev['tur'],
                })
              }
              style={inputStili}
            >
              <option value="Alım">Alım</option>
              <option value="Teslimat">Teslimat</option>
            </select>

            <label htmlFor="g-personel">Personel</label>
            <select
              id="g-personel"
              value={gorevForm.personelId}
              onChange={(e) =>
                setGorevForm({
                  ...gorevForm,
                  personelId: e.target.value,
                })
              }
              style={inputStili}
            >
              <option value="">Personel Seç</option>
              {ornekPersoneller.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.ad}
                </option>
              ))}
            </select>

            <label htmlFor="g-arac">Araç</label>
            <select
              id="g-arac"
              value={gorevForm.aracId}
              onChange={(e) =>
                setGorevForm({
                  ...gorevForm,
                  aracId: e.target.value,
                })
              }
              style={inputStili}
            >
              <option value="">Araç Seç</option>
              {araclar
                .filter((a) => a.durum === 'Müsait')
                .map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.plaka} - {a.model}
                  </option>
                ))}
            </select>

            {formHatasi && (
              <p role="alert" style={{ color: '#b91c1c' }}>
                {formHatasi}
              </p>
            )}

            <button type="button" onClick={gorevKaydet}>
              Görevi Kaydet
            </button>
            {' '}
            <button
              type="button"
              onClick={() => setGorevFormAcik(false)}
            >
              İptal
            </button>
          </div>
        </div>
      )}
    </section>
  )
}

export default AracTeslimatYonetimi