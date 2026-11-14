# Backend lojistik uyarlaması

14 Kasım 2026 tarihli uyarlama, `gamze` dalının `99b2a55` commitindeki SQL
sözleşmesini esas alır. Backend'in mevcut kullanıcı, firma, sipariş, fiziksel
kontrol ve teklif API'lerine taşıma görevi desteği ekler.

Randevu ve saat aralığı API'leri sonraki #25 geliştirmesinde eklendi;
güncel istemci sözleşmesi [randevu rehberindedir](appointments.md).

## Gamze'nin ekledikleri

- [6e89948](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/commit/6e89948):
  36 tablo ve 74 yabancı anahtarı gösteren ER diyagramları. Bu commit görselleştirme
  ekler; var olan SQL tablolarını değiştirmez.
- [1f33b2c](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/commit/1f33b2c):
  `36_seed_carpet_types.sql`. Yün, Shaggy, El Dokuması, Makine Dokuması, İpek,
  Kilim ve Diğer / Bilinmiyor katalog verilerini ekler. Mevcut kodların adını,
  açıklamasını veya aktiflik durumunu değiştirmez. `GET /api/carpet-types/`
  zaten veritabanındaki aktif kayıtları okur; sabit tür listesi eklenmedi.
- [99b2a55](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/commit/99b2a55):
  `37_transport_tasks.sql`. Randevuyu firma personeline ve araca bağlar;
  atayan kullanıcıyı, atama zamanını, notu ve durumu saklar. Aynı randevuda
  iptal edilmemiş yalnızca bir görev bulunabilir. Personel ve araç aynı
  firmaya ait olmalıdır.

## Taslak ve mimariyle ilişki

Paylaşılan proje taslağının 11. maddesi randevuda karşılıklı mutabakatı,
12. maddesi adresten alımı, 15.2. maddesi fiyat reddi sonrası geri teslimatı,
22. ve 26.3. maddeleri personel/araç atamasını, 30. maddesi rol tabanlı
yetkilendirmeyi tanımlar. Yeni modül bu kapsamı FastAPI REST API içinde uygular.
`pickup`, `delivery` ve `return` türleri randevudan okunur.

Mimari görselindeki Logistics bileşeni mevcut FastAPI uygulamasına bir router
ve servis olarak eklendi. Bu değişiklik AI, Redis, S3, bildirim veya ödeme
entegrasyonlarını tamamlamaz. Görevin tamamlanması teslimat doğrulaması değildir;
SMS/QR/imza doğrulaması ayrı bir geliştirmedir.

## Veritabanı ön koşulları

`gamze` dalındaki 01–35 SQL adımları kurulmuş olmalıdır. Yeni ORM modelleri
`vehicles`, `vendor_time_slots`, `appointments` ve `transport_tasks` alanlarını
SQL ile eşler. Taşıma modülü mevcut kaynakları kullanır; randevu ve saat aralığı
yönetimi #25'teki [randevu API'siyle](appointments.md) sağlanır. Araç ve personelin
tam oluşturma/güncelleme API'leri ayrı geliştirmelerdir.

Mevcut veritabanının yedeği alındıktan sonra eksik adımları kontrol edin:

1. `36_seed_carpet_types.sql` tekrar çalıştırılabilir katalog başlangıç verisidir.
2. `37_transport_tasks.sql`, `transport_tasks` tablosu henüz yoksa bir kez uygulanır.
3. `38_transport_tasks_insert_guard.sql`, taşıma ekleme doğrulama tetikleyicisini
   kurar/günceller; güncel PostgreSQL testleri bu dosyayı da kapsar.

01–35 ilk kurulum dosyalarını mevcut veritabanında yeniden çalıştırmayın.
37. dosya tekrar çalıştırılabilir değildir. Backend SQL çalıştırmaz veya
`create_all` çağırmaz; `.env` ve mevcut veritabanı bu uyarlamada değiştirilmedi.

## API kullanımı

Tüm çağrılar `Authorization: Bearer <access_token>` başlığı gerektirir.
Swagger: `/docs`, etiket: `Transport Tasks`.

Firma sahibi, firma yöneticisi veya operasyon personeli önce
`GET /api/transport-tasks/vendor/{vendor_id}/assignment-options` çağrısıyla aktif
kuryelerin `staff_id` değerlerini ve aktif araçları görebilir. `staff_id`,
`vendor_staff.id` değeridir; `users.id` değildir.

`POST /api/transport-tasks/`:

```json
{
  "appointment_id": 1,
  "staff_id": 5,
  "vehicle_id": 2,
  "notes": "Alım öncesi telefonla iletişim kurun."
}
```

`vendor_id` randevudan, `assigned_by` token içindeki kullanıcı kimliğinden,
`assigned_at` ve başlangıç durumu veritabanından alınır. İstemci bunları
gönderemez. Kurye üyeliği ve rolü, kullanıcı ve firma durumu, araç aktifliği
veritabanından tekrar kontrol edilir.

Firma görevleri `GET /api/transport-tasks/vendor/{vendor_id}?offset=0&limit=100`
ile listelenir; `limit` en fazla 200 olabilir. Kurye aynı endpointte yalnızca
kendi görevlerini görür. Tekil detay `GET /api/transport-tasks/{task_id}` ile
alınır. Başka firmanın veya başka kuryenin görev detayı 404 döner.

`PATCH /api/transport-tasks/{task_id}/status`:

```json
{"status": "in_progress"}
```

Geçişler: `assigned → in_progress → completed`. Firma sahibi, yöneticisi veya
operasyon personeli `assigned` veya `in_progress` görevini `cancelled` yapabilir.
Kurye kendi görevini başlatabilir/tamamlayabilir. Sonuçlanmış görev değişmez.
Atama değiştirmek için eski görev iptal edilir ve yeni görev açılır; ilk
atamanın kullanıcı/zaman/personel/araç kaydı korunur.

Randevu `confirmed` olmalı; sipariş alımda `pending`/`pickup_scheduled`,
teslimatta `ready_for_delivery`/`out_for_delivery`, geri teslimatta
`price_rejected`/`return_scheduled`/`returning` aşamasında olmalıdır.
Tamamlarken alımın `picked_up`/`at_facility`, teslimatın `delivered`, geri
teslimatın `returned` durumuna ilerlemiş olması da kabul edilir.

Çakışan saatlerde aynı personel veya araçla iki açık görev oluşturulamaz.
Bitişik saat aralıkları çakışma sayılmaz. PostgreSQL randevu, personel ve araç
satırlarını kilitleyerek eşzamanlı atamaları sıraya alır. SQL'deki kısmi benzersiz
indeks de aynı randevuda mükerrer görev oluşmasını engeller.

Bu ek kontroller API servisinde uygulanır; 37. SQL tek başına rol, aktiflik,
randevu onayı, durum geçişi ve saat çakışması denetimlerini içermez. SQL'i
doğrudan kullanan başka bir istemci aynı kuralları ayrıca uygulamalıdır.

Gamze'nin `8d9be94` commitindeki 38. SQL, görev eklerken `assigned` başlangıç
durumunu, aynı firmaya ait onaylı randevuyu, aktif personel/kullanıcı ve aracı
veritabanında da kontrol eder. Kurye rolü, atama yetkisi, saat çakışmaları ve
görev durum geçişleri servis tarafında korunmaya devam eder.

Görev işlemleri sipariş, randevu, teklif veya ödeme durumunu otomatik değiştirmez.
Mevcut sipariş/teklif akışı ve müşteri onayı/ödeme öncesi yıkama korumaları korunur.
İş kurallarına aykırı atamalar 409, yetkisiz işlemler 403, bulunamayan/gizlenen
kayıtlar 404, geçersiz istek gövdeleri 422 döner.

## Testler

Proje kökündeki mevcut sanal ortamla:

```bash
cd backend
../.venv/bin/python -m pytest -q
```

SQLite testleri API yetkilerini, eski token sonrası üyelik iptalini, firma
izolasyonunu, kaynak aktifliğini, saat çakışmasını, iptal/yeniden atama
geçmişini ve alım/teslimat/geri teslimat aşamalarını kontrol eder.

Gerçek PostgreSQL testleri için test sunucusunda veritabanı oluşturma yetkisi
olan bağlantıyı ayrı bir ortam değişkeniyle verin:

```bash
git fetch origin
cd backend
TEST_POSTGRES_ADMIN_URL=postgresql://TEST_USER@localhost:TEST_PORT/postgres \
  ../.venv/bin/python -m pytest tests/test_transport_postgresql.py -q
```

Bu testler `DATABASE_URL` kullanmaz. Her çalışmada benzersiz bir test veritabanı
oluşturur, yerel Git'teki `8d9be94` commitinden 01–38 SQL dosyalarını kurar ve
sonunda yalnızca kendi oluşturduğu veritabanını kaldırır. Gerçek SQL tetikleyicileri,
bileşik yabancı anahtarlar, kısmi benzersiz indeks, model alan/tip uyumu,
katalog seedinin tekrar çalıştırılması ve eşzamanlı atama yarışları doğrulanır.
Ortam değişkeni yoksa bu testler atlanır.

## GitHub takibi

- [#24 — Taşıma görevi API'si ve PostgreSQL doğrulaması](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/24):
  bu uyarlamanın karşılıklı incelemesi ve firma paneli entegrasyonu.
- [Backend PR #1](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/pull/1):
  `beyza → develop` backend değişiklikleri.
- [#25 — Randevu oluşturma ve karşılıklı onay akışı](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/25):
  randevu API'si, kapasite ve taşıma görevleriyle birlikte iptal/yeniden planlama.
- [#17 — SQL–backend sözleşmesi](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/17)
  ve [#18 — SQL lojistik tasarımı](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/18):
  daha geniş koordinasyon ve veri bütünlüğü kapsamı.
