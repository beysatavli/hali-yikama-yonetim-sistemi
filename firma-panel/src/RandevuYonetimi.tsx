import { useState } from 'react'

type RandevuDurumu =
  | 'Beklemede'
  | 'Onaylandı'
  | 'Tamamlandı'
  | 'İptal Edildi'

type RandevuTuru = 'Alım' | 'Teslimat'

type Randevu = {
  id: number
  siparisNo: number
  musteri: string
  telefon: string
  adres: string
  tarih: string
  saat: string
  tur: RandevuTuru
  durum: RandevuDurumu
}

const ornekRandevular: Randevu[] = [
  {
    id: 1,
    siparisNo: 1001,
    musteri: 'Ayşe Yılmaz',
    telefon: '0500 000 00 01',
    adres: 'Ataşehir, İstanbul',
    tarih: '2026-10-20',
    saat: '10:00',
    tur: 'Alım',
    durum: 'Beklemede',
  },
  {
    id: 2,
    siparisNo: 1002,
    musteri: 'Mehmet Demir',
    telefon: '0500 000 00 02',
    adres: 'Kadıköy, İstanbul',
    tarih: '2026-10-21',
    saat: '14:00',
    tur: 'Teslimat',
    durum: 'Onaylandı',
  },
]

const bosForm = {
  siparisNo: '',
  musteri: '',
  telefon: '',
  adres: '',
  tarih: '',
  saat: '',
  tur: 'Alım' as RandevuTuru,
  durum: 'Beklemede' as RandevuDurumu,
}

function RandevuYonetimi() {
  const [randevular, setRandevular] =
    useState<Randevu[]>(ornekRandevular)

  const [arama, setArama] = useState('')
  const [filtre, setFiltre] = useState('Tümü')
  const [formAcik, setFormAcik] = useState(false)
  const [duzenlenenId, setDuzenlenenId] = useState<number | null>(null)
  const [form, setForm] = useState({ ...bosForm })
  const [hata, setHata] = useState('')

  const filtrelenmis = randevular.filter((r) => {
    const aranan = arama.toLocaleLowerCase('tr-TR')

    const eslesiyor =
      r.musteri.toLocaleLowerCase('tr-TR').includes(aranan) ||
      r.telefon.includes(aranan) ||
      String(r.siparisNo).includes(aranan)

    return eslesiyor &&
      (filtre === 'Tümü' || r.durum === filtre)
  })

  const formKapat = () => {
    setFormAcik(false)
    setDuzenlenenId(null)
    setHata('')
  }

  const yeniRandevu = () => {
    setForm({ ...bosForm })
    setDuzenlenenId(null)
    setHata('')
    setFormAcik(true)
  }

  const duzenle = (r: Randevu) => {
    setForm({
      siparisNo: String(r.siparisNo),
      musteri: r.musteri,
      telefon: r.telefon,
      adres: r.adres,
      tarih: r.tarih,
      saat: r.saat,
      tur: r.tur,
      durum: r.durum,
    })
    setDuzenlenenId(r.id)
    setHata('')
    setFormAcik(true)
  }

  const kaydet = () => {
    const siparisNo = Number(form.siparisNo)

    if (
      !Number.isInteger(siparisNo) ||
      siparisNo <= 0 ||
      !form.musteri.trim() ||
      !form.telefon.trim() ||
      !form.adres.trim() ||
      !form.tarih ||
      !form.saat
    ) {
      setHata('Lütfen bütün alanları geçerli şekilde doldurun.')
      return
    }

    const yeniKayit: Randevu = {
      id:
        duzenlenenId ??
        Math.max(0, ...randevular.map((r) => r.id)) + 1,
      siparisNo,
      musteri: form.musteri.trim(),
      telefon: form.telefon.trim(),
      adres: form.adres.trim(),
      tarih: form.tarih,
      saat: form.saat,
      tur: form.tur,
      durum: form.durum,
    }

    setRandevular((onceki) =>
      duzenlenenId === null
        ? [...onceki, yeniKayit]
        : onceki.map((r) =>
            r.id === duzenlenenId ? yeniKayit : r
          )
    )

    formKapat()
  }

  const durumGuncelle = (
    id: number,
    durum: RandevuDurumu
  ) => {
    setRandevular((onceki) =>
      onceki.map((r) =>
        r.id === id ? { ...r, durum } : r
      )
    )
  }

  const inputStili = {
    width: '100%',
    padding: 11,
    marginTop: 6,
    marginBottom: 15,
    border: '1px solid #cbd5e1',
    borderRadius: 8,
    fontFamily: 'inherit',
  }

  return (
    <section className="content-card">
      <h2>Randevu Yönetimi</h2>

      <p>
        Halı alım ve teslimat randevularını
        görüntüleyebilir ve planlayabilirsiniz.
      </p>

      <p>
        <strong>Demo:</strong> Değişiklikler henüz backend'e
        kaydedilmez. Sayfa yenilenirse örnek veriler geri gelir.
      </p>

      <div style={{
        display: 'flex',
        flexWrap: 'wrap',
        gap: 12,
        marginBottom: 24,
      }}>
        <input
          value={arama}
          onChange={(e) => setArama(e.target.value)}
          placeholder="Müşteri, telefon veya sipariş no ara..."
          aria-label="Randevu ara"
          style={{
            ...inputStili,
            flex: 1,
            minWidth: 200,
            width: 'auto',
            margin: 0,
          }}
        />

        <select
          value={filtre}
          onChange={(e) => setFiltre(e.target.value)}
          aria-label="Randevu durum filtresi"
          style={{ ...inputStili, width: 'auto', margin: 0 }}
        >
          <option value="Tümü">Tüm Durumlar</option>
          <option value="Beklemede">Beklemede</option>
          <option value="Onaylandı">Onaylandı</option>
          <option value="Tamamlandı">Tamamlandı</option>
          <option value="İptal Edildi">İptal Edildi</option>
        </select>

        <button type="button" onClick={yeniRandevu}>
          + Yeni Randevu
        </button>
      </div>

      <div style={{ overflowX: 'auto' }}>
        <table style={{
          width: '100%',
          borderCollapse: 'collapse',
          textAlign: 'left',
        }}>
          <thead>
            <tr>
              {[
                'Sipariş No',
                'Müşteri',
                'Tarih',
                'Saat',
                'Tür',
                'Durum',
                'İşlemler',
              ].map((baslik) => (
                <th
                  key={baslik}
                  style={{
                    padding: 12,
                    borderBottom: '1px solid #e2e8f0',
                    whiteSpace: 'nowrap',
                  }}
                >
                  {baslik}
                </th>
              ))}
            </tr>
          </thead>

          <tbody>
            {filtrelenmis.map((r) => (
              <tr key={r.id}>
                <td style={{ padding: 12 }}>#{r.siparisNo}</td>
                <td style={{ padding: 12 }}>{r.musteri}</td>
                <td style={{ padding: 12 }}>{r.tarih}</td>
                <td style={{ padding: 12 }}>{r.saat}</td>
                <td style={{ padding: 12 }}>{r.tur}</td>
                <td style={{ padding: 12 }}>
                  <select
                    aria-label={`${r.musteri} randevu durumu`}
                    value={r.durum}
                    onChange={(e) =>
                      durumGuncelle(
                        r.id,
                        e.target.value as RandevuDurumu
                      )
                    }
                  >
                    <option value="Beklemede">Beklemede</option>
                    <option value="Onaylandı">Onaylandı</option>
                    <option value="Tamamlandı">Tamamlandı</option>
                    <option value="İptal Edildi">İptal Edildi</option>
                  </select>
                </td>
                <td style={{ padding: 12 }}>
                  <button
                    type="button"
                    onClick={() => duzenle(r)}
                  >
                    Düzenle / Detay
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>

        {filtrelenmis.length === 0 && (
          <p style={{ padding: 20, textAlign: 'center' }}>
            Randevu bulunamadı.
          </p>
        )}
      </div>

      {formAcik && (
        <div style={{
          position: 'fixed',
          inset: 0,
          background: 'rgba(15,23,42,0.55)',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          zIndex: 1000,
          padding: 20,
        }}>
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Randevu Formu"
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
            <h2>
              {duzenlenenId === null
                ? 'Yeni Randevu'
                : 'Randevu Düzenle'}
            </h2>

            <label htmlFor="r-siparis">Sipariş Numarası</label>
            <input
              id="r-siparis"
              type="number"
              min="1"
              value={form.siparisNo}
              onChange={(e) =>
                setForm({ ...form, siparisNo: e.target.value })
              }
              style={inputStili}
            />

            <label htmlFor="r-musteri">Müşteri</label>
            <input
              id="r-musteri"
              value={form.musteri}
              onChange={(e) =>
                setForm({ ...form, musteri: e.target.value })
              }
              style={inputStili}
            />

            <label htmlFor="r-telefon">Telefon</label>
            <input
              id="r-telefon"
              value={form.telefon}
              onChange={(e) =>
                setForm({ ...form, telefon: e.target.value })
              }
              style={inputStili}
            />

            <label htmlFor="r-adres">Alım / Teslimat Adresi</label>
            <textarea
              id="r-adres"
              rows={2}
              value={form.adres}
              onChange={(e) =>
                setForm({ ...form, adres: e.target.value })
              }
              style={inputStili}
            />

            <label htmlFor="r-tarih">Tarih</label>
            <input
              id="r-tarih"
              type="date"
              value={form.tarih}
              onChange={(e) =>
                setForm({ ...form, tarih: e.target.value })
              }
              style={inputStili}
            />

            <label htmlFor="r-saat">Saat</label>
            <input
              id="r-saat"
              type="time"
              value={form.saat}
              onChange={(e) =>
                setForm({ ...form, saat: e.target.value })
              }
              style={inputStili}
            />

            <label htmlFor="r-tur">Randevu Türü</label>
            <select
              id="r-tur"
              value={form.tur}
              onChange={(e) =>
                setForm({
                  ...form,
                  tur: e.target.value as RandevuTuru,
                })
              }
              style={inputStili}
            >
              <option value="Alım">Alım</option>
              <option value="Teslimat">Teslimat</option>
            </select>

            <label htmlFor="r-durum">Durum</label>
            <select
              id="r-durum"
              value={form.durum}
              onChange={(e) =>
                setForm({
                  ...form,
                  durum: e.target.value as RandevuDurumu,
                })
              }
              style={inputStili}
            >
              <option value="Beklemede">Beklemede</option>
              <option value="Onaylandı">Onaylandı</option>
              <option value="Tamamlandı">Tamamlandı</option>
              <option value="İptal Edildi">İptal Edildi</option>
            </select>

            {hata && (
              <p role="alert" style={{ color: '#b91c1c' }}>
                {hata}
              </p>
            )}

            <div style={{ display: 'flex', gap: 10 }}>
              <button type="button" onClick={kaydet}>
                Kaydet
              </button>
              <button type="button" onClick={formKapat}>
                İptal
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  )
}

export default RandevuYonetimi