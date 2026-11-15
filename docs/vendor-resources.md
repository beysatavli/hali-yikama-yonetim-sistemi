# Firma personeli rol ve araç API rehberi

[#27](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/27), mevcut
kullanıcıları firma personeline bağlar, firma içi görevlerini ve araçlarını
yönetir. Firma bu kaynakları SQL'e elle kayıt girmeden taşıma API'sinde
kullanabilir. Güncel SQL dayanağı `gamze/60839d3` SQL 01–44'tür; personel/araç
tabloları 31–33, taşıma korumaları ve geçmişi 37–44 adımlarındadır.
Şema veya mevcut veritabanı bu geliştirmede değiştirilmez.

## Yetki matrisi

Tüm çağrılar `Authorization: Bearer <access_token>` gerektirir. Firma onaylı,
kullanıcı ve ilgili firma görevi aktif olmalıdır. Token rolü tek başına yetmez.

| İşlem | Firma sahibi | Firma yöneticisi | Operasyon | Kurye / kalite |
| --- | --- | --- | --- | --- |
| Personel listesi/detayı | Evet | Evet | Hayır | Hayır |
| Normal personel ekleme/durum/görev | Evet | Evet | Hayır | Hayır |
| Yönetici atama veya yöneticiye müdahale | Evet | Hayır | Hayır | Hayır |
| Araç yönetimi | Evet | Evet | Evet | Hayır |

Her aktif kullanıcı `/api/vendor-staff/me` ile yalnızca kendi üyeliklerini görür.

Yönetici kendi üyeliğini değiştiremez; başka yöneticiye veya firma sahibine
müdahale edemez. Firma sahibinin yetkisi `vendors.owner_user_id` alanından gelir;
personel API'siyle sahiplik atanamaz/devredilemez. `admin`, `super_admin` ve
`vendor_owner` görevleri bu API'nin istek şemasında kabul edilmez.

## Mevcut kullanıcıyı personel yapma

`POST /api/vendor-staff/vendor/{vendor_id}`:

```json
{"user_id": 42, "roles": ["courier"]}
```

Kullanıcı önceden hesabını açmış olmalıdır; kendi kimliğini `/api/users/me` ile
öğrenebilir. Bu modül kullanıcıların tamamını arama, davet gönderme veya personel
adına parola oluşturma içermez. Yanıt 201'dir. Dönen `id`, `vendor_staff.id`
değeridir; taşıma atamasındaki `staff_id` için bu kimlik kullanılmalıdır.

İzin verilen görevler: `vendor_manager`, `operations_staff`, `courier`,
`quality_control`. Bir veya daha fazla görev verilebilir; tekrar eden görev
reddedilir. `vendor_manager` yalnızca firma sahibi tarafından atanır.

Personel yanıtı üyelik kimliği, firma/kullanıcı kimliği, ad, aktiflik, katılım ve
ayrılış tarihleri ile görev geçmişini içerir. Parola, e-posta ve telefon
bu listelerde paylaşılmaz. Görev kayıtları `assigned_by`, `assigned_at`,
`revoked_by`, `revoked_at` alanlarını içerir.

- `GET /api/vendor-staff/vendor/{vendor_id}`: pasif/ayrılmış kayıtlar dahil liste.
- `active_only=true`: yalnızca aktif, başlamış ve ayrılmamış üyelikler.
- `GET /api/vendor-staff/{staff_id}`: yetkili firma yönetiminin detay görünümü.
- `GET /api/vendor-staff/me`: aktif kullanıcının kendi firma üyelikleri/geçmişi.

Listeler `offset` ve en fazla 200 olan `limit` ile sayfalanır.

## Görev atama ve geri alma

`POST /api/vendor-staff/{staff_id}/roles`:

```json
{"role_code": "quality_control"}
```

Üyelik ve kullanıcı aktif olmalıdır. Aynı görev aktif olarak ikinci kez atanamaz.
`PATCH /api/vendor-staff/{staff_id}/roles/{role_id}/revoke` gövdesiz çağrılır;
kaldıran kullanıcı kimlikten, zaman sunucu/veritabanından alınır. Eski kayıt
silinmez veya tekrar aktif yapılmaz; aynı görev tekrar verilirse yeni kayıt açılır.

## Aktif pasif ve ayrılmış üyelik

`PATCH /api/vendor-staff/{staff_id}/status`:

```json
{"status": "inactive"}
```

- `inactive`: geçici pasifleştirme; görev atama kayıtları korunur ama yetki vermez.
- `active`: ayrılmamış, aktif kullanıcıya bağlı üyeliği yeniden etkinleştirir;
  ayrıca kaldırılmamış görevler yeniden geçerli olur.
- `left`: ayrılış tarihini kaydeder, pasifleştirir ve tüm aktif görevleri kaldırır.

Ayrılmış kayıt değiştirilemez/yeniden açılamaz. SQL'de firma/kullanıcı başına
tek üyelik bulunduğundan geçmişi silmeden yeniden işe alma için ayrı geçmiş
modeli geliştirilmelidir. Bu API eski ayrılış bilgisini sıfırlamaz. Geçici
aktif/pasif değişikliklerin tam zaman çizelgesi bu şemada bulunmaz; yalnızca
görev atama/kaldırma ve ayrılış bilgileri korunur.

## Giriş ve firma kapsamı

Girişte genel `user_roles` listesine, aktif/onaylı firmalardaki aktif üyelik
görevleri eklenerek token ve giriş yanıtı üretilir. `/api/users/me` aynı etkin
rol görünümünü döndürür. Firma görevi için genel `user_roles` tablosuna kayıt
eklenmez/silinmez.

Yeni görev verildikten sonra eski token yeni rolü içermez; kullanıcı yeniden
giriş yapmalıdır. Görev/üyelik kaldırıldığında eski token rolü içerse bile ilgili
firmadaki işlem veritabanı kontrolünde reddedilir. Başka firmadaki üyelikler
etkilenmez. Düz rol listesi firma seçimi yerine geçmez; istemci hangi firmada
hangi üyelik bulunduğunu `/api/vendor-staff/me` üzerinden ayırt etmelidir.

## Araç kaydı ve yönetimi

`POST /api/vehicles/vendor/{vendor_id}`:

```json
{
  "license_plate": "34 ABC 123",
  "brand": "Örnek Marka",
  "model": "Panelvan",
  "capacity_sqm": "100.500",
  "status": "active"
}
```

Plaka boşlukları kaldırılarak büyük harfe çevrilir; SQL ile uyumlu 4–20 ASCII
harf/rakam kabul edilir ve plaka tüm firmalar arasında benzersizdir. Kapasite
pozitif/sonlu, en fazla 3 ondalık ve toplam 10 basamak olmalıdır. API'de
`capacity_sqm` kesin ondalık metni olarak döner; `null` kapasitenin girilmediğini
belirtir. Bu alan yük alanını hesaplayıp araç rezervasyonu yapmaz; toplam m²
uygunluk planlaması ayrı lojistik kapsamıdır.

- `GET /api/vehicles/vendor/{vendor_id}`: arşivlenmemiş araçlar.
- `active_only=true`: yalnızca aktif araçlar.
- `include_archived=true`: arşivlenmiş kayıtları da dahil eder.
- `GET /api/vehicles/{vehicle_id}`: kendi firmanızın araç detayı ve geçmiş kaydı.
- `PATCH /api/vehicles/{vehicle_id}`: plaka, marka/model, kapasite, durum, not.
- `DELETE /api/vehicles/{vehicle_id}`: fiziksel silmez; `inactive` ve `deleted_at`
  ile arşivler, güncel kaydı 200 olarak döndürür.

Durumlar `active`, `maintenance`, `inactive` olabilir. Arşivlenmiş araç
değiştirilemez/geri açılamaz ve plakası başka kayıtta tekrar kullanılamaz.
Herhangi bir taşıma atama geçmişi varsa plaka değiştirilemez; geçmiş atamanın
hangi araca ait olduğunu korumak için farklı plaka yeni araç kaydı gerektirir.

## Açık görev ve eşzamanlılık

`assigned` veya `in_progress` taşıma görevi bulunan personel pasifleştirilemez,
ayrılamaz ve kurye görevi kaldırılamaz. Aracın not dışındaki alanları
değiştirilemez ve araç arşivlenemez. Önce taşıma API'sinde görevi tamamlayın veya
uygun iptal/yeni atama akışını yürütün; kaynak API'si görevi otomatik iptal etmez.

Personel/araç satırları ve yönetim değişikliklerinde firma satırı kilitlenir;
atama ile kaynak değişikliği sıraya girer. Açık görev kontrolü kaynak kilidinden
sonra yapılır. Bu API kuralları, doğrudan SQL kullanan başka bir istemcinin bütün
değişikliklerini engelleyen kaynak güncelleme tetikleyicileri değildir. SQL 38–40
taşıma ekleme, atama geçmişi/durum ve başlatma kontrollerini ayrıca uygular.

## Hata ve doğrulama sözleşmesi

401 token, 403 yetki, 404 bulunamayan kaynak, 409 mevcut üyelik/görev/plaka,
açık taşıma veya durum çakışması, 422 geçersiz istek alanı anlamına gelir.
Başka firmaya ait mevcut kaynakta yetki kontrolü 403 döndürür. İstemci 409
sonrasında kayıtları yeniden okumalıdır.

```bash
git fetch origin
cd backend
TEST_POSTGRES_ADMIN_URL=postgresql://TEST_USER@localhost:TEST_PORT/postgres \
  ../.venv/bin/python -m pytest -q
```

Testler uygulamanın veritabanını kullanmaz; ayrı test sunucusunda benzersiz geçici
veritabanları oluşturur, `gamze/60839d3` SQL 01–44 kurar ve sonunda kendi veritabanlarını
kaldırır. Ortam değişkeni yoksa PostgreSQL testleri atlanır. Senaryolar gerçek
girişten taşıma tamamlamaya, yetki yükseltme/başka firma erişimi engellemeye,
eski token sonrası yetki kaldırmaya, görev geçmişine ve eşzamanlı kaynak
değişikliği/atamaya uzanır.

14 Kasım 2026 doğrulaması: bu bağımsız dalda SQL 01–40 ile **186 passed,
1 warning**. Yeni personel/araç kapsamı 44 API testi ve 8 PostgreSQL testidir;
mevcut backend/lojistik regresyonları toplamın içindedir. Uyarı mevcut
Starlette/httpx deprecation uyarısıdır. Mobil/firma panelinin uçtan uca
entegrasyonu ve gerçek ödeme sağlayıcısı bu sonuçla tamamlanmış sayılmaz.

15 Kasım 2026'da `beyza` üzerinde randevu ve görev geçmişiyle birlikte
SQL 01–44 doğrulaması: **271 passed, 1 warning**. Kaynak `570efa0` commitinin
geçmişi yerel birleştirmede korundu. Personel ekleme/girişten müşteri randevusunun
tamamlanmasına kadar birleşik HTTP senaryosu [lojistik rehberinde](backend-logistics.md)
açıklanır.

## Dal ve inceleme

İş dalı `feat/vendor-staff-vehicles`, taban `beyza/fbcf7f2`'dir. Randevu PR #26
bu dalın bağımlılığı değildir; iki iş aynı backend tabanından ayrı incelenir.
Ana backend PR #1 henüz `develop` dalına alınmadığından bu PR da `beyza` dalını
hedefler. İnceleme ve entegrasyon sonrası dal hedefi ekipçe değerlendirilir.
#27, SQL incelemesi #17/#19 ve istemci entegrasyonu #9 tamamlanana kadar açık kalır.

## Araç güncellemesi inceleme takibi — 15 Kasım 2026

Gamze'nin [PR #28 yorumunda](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/pull/28#issuecomment-6894364294)
ve [demo PR #30 yorumunda](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/pull/30#issuecomment-6894393821)
bildirdiği plaka/marka güncellemesi için `VehicleUpdate` doğrulayıcıları kendi
sınıfında tanımlandı. `VehicleCreate` modeline bağlı classmethod'lar yeniden
dekore edilmez; iki model ortak sade normalizasyon fonksiyonlarını çağırır.

Plaka normalizasyonu, marka/model kırpma, izin verilen `null` değerleri,
geçersiz tip/boş metin ve PATCH sonucunun tekrar okunması regresyonlarla
kontrol edilir. Odaklı komut:

```bash
cd backend
../.venv/bin/python -m pytest tests/test_vehicle_schemas.py tests/test_vendor_resources.py -q
```

Pydantic 2.10.6, 2.11.10, 2.12.5 ve projede sabitlenen 2.13.5 ile bu kapsam
**63 test** olarak doğrulandı. Eski kodla bildirilen hata bu dört yerel sürümde
tekrarlanmadı; Gamze'nin tam traceback ve ortam bilgisi yorumlarda bulunmuyor.
Bu düzenleme, bildirilen doğrulayıcı kullanımını giderir; Gamze'nin ortamındaki
altı başarısız testin yeniden çalıştırılması ayrıca doğrulanmalıdır.
