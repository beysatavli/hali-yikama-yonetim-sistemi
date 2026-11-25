import { useState } from 'react'

type Gun = {
  ad: string
  acik: boolean
  baslangic: string
  bitis: string
}

type FirmaBilgileri = {
  firmaAdi: string
  telefon: string
  eposta: string
  adres: string
  bolgeler: string[]
  gunler: Gun[]
  gunlukKapasite: number
  aktif: boolean
}

const baslangicBilgileri: FirmaBilgileri = {
  firmaAdi: 'Örnek Halı Yıkama',
  telefon: '0216 000 00 00',
  eposta: 'ornek@firma.com',
  adres: 'Ataşehir, İstanbul',
  bolgeler: ['Ataşehir', 'Kadıköy', 'Üsküdar'],
  gunler: [
    { ad: 'Pazartesi', acik: true, baslangic: '09:00', bitis: '18:00' },
    { ad: 'Salı', acik: true, baslangic: '09:00', bitis: '18:00' },
    { ad: 'Çarşamba', acik: true, baslangic: '09:00', bitis: '18:00' },
    { ad: 'Perşembe', acik: true, baslangic: '09:00', bitis: '18:00' },
    { ad: 'Cuma', acik: true, baslangic: '09:00', bitis: '18:00' },
    { ad: 'Cumartesi', acik: true, baslangic: '10:00', bitis: '16:00' },
    { ad: 'Pazar', acik: false, baslangic: '09:00', bitis: '18:00' },
  ],
  gunlukKapasite: 15,
  aktif: true,
}

function FirmaAyarlari() {
  const [bilgiler, setBilgiler] =
    useState<FirmaBilgileri>(baslangicBilgileri)

  const [yeniBolge, setYeniBolge] = useState('')
  const [mesaj, setMesaj] = useState('')
  const [kaydedilen, setKaydedilen] =
    useState<FirmaBilgileri>(baslangicBilgileri)

  const inputStili = {
    width: '100%',
    padding: 11,
    border: '1px solid #cbd5e1',
    borderRadius: 8,
    marginTop: 6,
    marginBottom: 18,
    fontFamily: 'inherit',
    boxSizing: 'border-box' as const,
  }

  const alanGuncelle = (
    alan: 'firmaAdi' | 'telefon' | 'eposta' | 'adres',
    deger: string
  ) => {
    setBilgiler((onceki) => ({
      ...onceki,
      [alan]: deger,
    }))
    setMesaj('')
  }

  const bolgeEkle = () => {
    const bolge = yeniBolge.trim()

    if (!bolge) {
      setMesaj('Lütfen hizmet bölgesi girin.')
      return
    }

    const mevcut = bilgiler.bolgeler.some(
      (item) =>
        item.toLocaleLowerCase('tr-TR') ===
        bolge.toLocaleLowerCase('tr-TR')
    )

    if (mevcut) {
      setMesaj('Bu hizmet bölgesi zaten kayıtlı.')
      return
    }

    setBilgiler((onceki) => ({
      ...onceki,
      bolgeler: [...onceki.bolgeler, bolge],
    }))

    setYeniBolge('')
    setMesaj('')
  }

  const bolgeSil = (bolge: string) => {
    setBilgiler((onceki) => ({
      ...onceki,
      bolgeler: onceki.bolgeler.filter(
        (item) => item !== bolge
      ),
    }))
    setMesaj('')
  }

  const gunGuncelle = (
    ad: string,
    alan: 'acik' | 'baslangic' | 'bitis',
    deger: boolean | string
  ) => {
    setBilgiler((onceki) => ({
      ...onceki,
      gunler: onceki.gunler.map((gun) =>
        gun.ad === ad
          ? { ...gun, [alan]: deger }
          : gun
      ),
    }))
    setMesaj('')
  }

  const kaydet = () => {
    if (
      !bilgiler.firmaAdi.trim() ||
      !bilgiler.telefon.trim() ||
      !bilgiler.eposta.trim() ||
      !bilgiler.adres.trim()
    ) {
      setMesaj('Lütfen tüm firma bilgilerini doldurun.')
      return
    }

    if (
      !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(bilgiler.eposta)
    ) {
      setMesaj('Geçerli bir e-posta adresi girin.')
      return
    }

    if (
      !Number.isInteger(bilgiler.gunlukKapasite) ||
      bilgiler.gunlukKapasite < 1
    ) {
      setMesaj('Günlük randevu kapasitesi en az 1 olmalıdır.')
      return
    }

    const hataliSaat = bilgiler.gunler.some(
      (gun) =>
        gun.acik && gun.baslangic >= gun.bitis
    )

    if (hataliSaat) {
      setMesaj(
        'Çalışma saatlerinde bitiş saati başlangıçtan sonra olmalıdır.'
      )
      return
    }

    setKaydedilen({
      ...bilgiler,
      bolgeler: [...bilgiler.bolgeler],
      gunler: bilgiler.gunler.map((gun) => ({ ...gun })),
    })

    setMesaj('Firma ayarları demo ortamında kaydedildi.')
  }

  const degisiklikleriGeriAl = () => {
    setBilgiler({
      ...kaydedilen,
      bolgeler: [...kaydedilen.bolgeler],
      gunler: kaydedilen.gunler.map((gun) => ({ ...gun })),
    })
    setYeniBolge('')
    setMesaj('Kaydedilmemiş değişiklikler geri alındı.')
  }

  return (
    <section className="content-card">
      <h2>Firma Ayarları</h2>

      <p>
        Firma bilgilerinizi, hizmet bölgelerinizi,
        çalışma saatlerinizi ve randevu kapasitenizi yönetin.
      </p>

      <p>
        <strong>Demo:</strong> Değişiklikler yalnızca
        bu sayfa açıkken geçerlidir. Henüz veritabanına
        kaydedilmez.
      </p>

      <div
        style={{
          border: '1px solid #e2e8f0',
          padding: 22,
          borderRadius: 12,
          marginTop: 24,
          marginBottom: 24,
        }}
      >
        <h3>Firma Bilgileri</h3>

        <label htmlFor="firma-adi">Firma Adı</label>
        <input
          id="firma-adi"
          value={bilgiler.firmaAdi}
          onChange={(e) =>
            alanGuncelle('firmaAdi', e.target.value)
          }
          style={inputStili}
        />

        <label htmlFor="firma-telefon">Telefon</label>
        <input
          id="firma-telefon"
          type="tel"
          value={bilgiler.telefon}
          onChange={(e) =>
            alanGuncelle('telefon', e.target.value)
          }
          style={inputStili}
        />

        <label htmlFor="firma-eposta">E-posta</label>
        <input
          id="firma-eposta"
          type="email"
          value={bilgiler.eposta}
          onChange={(e) =>
            alanGuncelle('eposta', e.target.value)
          }
          style={inputStili}
        />

        <label htmlFor="firma-adres">Adres</label>
        <textarea
          id="firma-adres"
          rows={3}
          value={bilgiler.adres}
          onChange={(e) =>
            alanGuncelle('adres', e.target.value)
          }
          style={inputStili}
        />
      </div>

      <div
        style={{
          border: '1px solid #e2e8f0',
          padding: 22,
          borderRadius: 12,
          marginBottom: 24,
        }}
      >
        <h3>Hizmet Bölgeleri</h3>
        <p>Halı alımı ve teslimatı yaptığınız ilçeleri belirleyin.</p>

        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            gap: 10,
            marginBottom: 20,
          }}
        >
          {bilgiler.bolgeler.map((bolge) => (
            <div
              key={bolge}
              style={{
                background: '#e0f2f1',
                borderRadius: 8,
                padding: '9px 12px',
                display: 'flex',
                gap: 12,
                alignItems: 'center',
              }}
            >
              <span>{bolge}</span>

              <button
                type="button"
                onClick={() => bolgeSil(bolge)}
                aria-label={`${bolge} bölgesini kaldır`}
                style={{
                  background: '#b91c1c',
                  color: 'white',
                  border: 'none',
                  borderRadius: 6,
                  cursor: 'pointer',
                }}
              >
                Sil
              </button>
            </div>
          ))}
        </div>

        <div
          style={{
            display: 'flex',
            gap: 10,
            flexWrap: 'wrap',
          }}
        >
          <input
            aria-label="Yeni hizmet bölgesi"
            placeholder="Örneğin: Maltepe"
            value={yeniBolge}
            onChange={(e) => setYeniBolge(e.target.value)}
            style={{
              ...inputStili,
              flex: 1,
              minWidth: 180,
              width: 'auto',
              margin: 0,
            }}
          />

          <button type="button" onClick={bolgeEkle}>
            + Bölge Ekle
          </button>
        </div>
      </div>

      <div
        style={{
          border: '1px solid #e2e8f0',
          padding: 22,
          borderRadius: 12,
          marginBottom: 24,
        }}
      >
        <h3>Çalışma Saatleri</h3>

        {bilgiler.gunler.map((gun) => (
          <div
            key={gun.ad}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 15,
              flexWrap: 'wrap',
              padding: '12px 0',
              borderBottom: '1px solid #e2e8f0',
            }}
          >
            <label
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                minWidth: 155,
              }}
            >
              <input
                type="checkbox"
                checked={gun.acik}
                onChange={(e) =>
                  gunGuncelle(
                    gun.ad,
                    'acik',
                    e.target.checked
                  )
                }
              />
              {gun.ad}
            </label>

            <label>
              Açılış
              <input
                aria-label={`${gun.ad} açılış saati`}
                type="time"
                disabled={!gun.acik}
                value={gun.baslangic}
                onChange={(e) =>
                  gunGuncelle(
                    gun.ad,
                    'baslangic',
                    e.target.value
                  )
                }
                style={{
                  ...inputStili,
                  margin: '5px 0 0',
                }}
              />
            </label>

            <label>
              Kapanış
              <input
                aria-label={`${gun.ad} kapanış saati`}
                type="time"
                disabled={!gun.acik}
                value={gun.bitis}
                onChange={(e) =>
                  gunGuncelle(
                    gun.ad,
                    'bitis',
                    e.target.value
                  )
                }
                style={{
                  ...inputStili,
                  margin: '5px 0 0',
                }}
              />
            </label>
          </div>
        ))}
      </div>

      <div
        style={{
          border: '1px solid #e2e8f0',
          padding: 22,
          borderRadius: 12,
          marginBottom: 24,
        }}
      >
        <h3>Randevu ve Hizmet Ayarları</h3>

        <label htmlFor="gunluk-kapasite">
          Günlük Randevu Kapasitesi
        </label>

        <input
          id="gunluk-kapasite"
          type="number"
          min="1"
          value={bilgiler.gunlukKapasite}
          onChange={(e) =>
            setBilgiler((onceki) => ({
              ...onceki,
              gunlukKapasite: Number(e.target.value),
            }))
          }
          style={{
            ...inputStili,
            maxWidth: 200,
          }}
        />

        <h3>Firma Hizmet Durumu</h3>

        <label
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 10,
            marginTop: 14,
          }}
        >
          <input
            type="checkbox"
            checked={bilgiler.aktif}
            onChange={(e) =>
              setBilgiler((onceki) => ({
                ...onceki,
                aktif: e.target.checked,
              }))
            }
          />

          {bilgiler.aktif
            ? 'Firma aktif - hizmet veriyor'
            : 'Firma pasif - hizmete kapalı'}
        </label>
      </div>

      {mesaj && (
        <p
          role="status"
          style={{
            color: mesaj.includes('kaydedildi')
              ? '#166534'
              : '#b45309',
            fontWeight: 600,
          }}
        >
          {mesaj}
        </p>
      )}

      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          gap: 12,
          marginTop: 22,
        }}
      >
        <button
          type="button"
          onClick={kaydet}
          style={{
            background: '#00897b',
            color: 'white',
            border: 'none',
            padding: '12px 20px',
            borderRadius: 8,
            cursor: 'pointer',
          }}
        >
          Değişiklikleri Kaydet
        </button>

        <button
          type="button"
          onClick={degisiklikleriGeriAl}
          style={{
            padding: '12px 20px',
            borderRadius: 8,
            cursor: 'pointer',
          }}
        >
          Değişiklikleri Geri Al
        </button>
      </div>
    </section>
  )
}

export default FirmaAyarlari