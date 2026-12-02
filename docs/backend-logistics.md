# Backend lojistik uyarlaması

15 Kasım 2026 tarihli güncelleme, `gamze` dalının `60839d3` commitindeki
SQL 01–44 sözleşmesini esas alır. Backend'in mevcut kullanıcı, firma, sipariş,
fiziksel kontrol ve teklif API'lerine taşıma görevi ve salt okunur durum geçmişi sağlar.

Randevu/saat aralığı, personel/araç, demo alım ve durum geçmişi API'leri
`demo/0.1` dalında SQL 01–44 ile birlikte çalışır.
İstemci sözleşmeleri [randevu](appointments.md) ve [kaynak yönetimi](vendor-resources.md)
rehberlerindedir.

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
- `594c6bd` ile tamamlanan SQL 38–40: eklemede kaynak uygunluğu,
  atama geçmişinin korunması, durum geçişleri ve başlatma kontrolleri.
- `60839d3` ile tamamlanan SQL 41–44: görev tamamlamada bağlı randevunun
  tamamlanması, randevu iptalinde bağlı görevin denetlenmesi, değiştirilemeyen
  durum geçmişi ve Türkçe etiketli `transport_task_history_view` görünümü.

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
SQL ile eşler. Randevu ve saat aralığı yönetimi [randevu API'siyle](appointments.md),
personel ve araç yönetimi [kaynak API'siyle](vendor-resources.md) sağlanır.
Demo entegrasyon dalı iki modülü de içerir.

Mevcut veritabanının yedeği alındıktan sonra eksik adımları kontrol edin:

1. `36_seed_carpet_types.sql` tekrar çalıştırılabilir katalog başlangıç verisidir.
2. `37_transport_tasks.sql`, `transport_tasks` tablosu henüz yoksa bir kez uygulanır.
3. 38–42 adımları görev/randevu korumalarını kurar; önceki adımlar etkin olmalıdır.
4. 43 durum geçmişi tablosunu ve yazma/koruma tetikleyicilerini kurar.
5. 44 Türkçe raporlama görünümünü kurar. API durum kodlarını 43 tablosundan okur.

01–35 ilk kurulum dosyalarını mevcut veritabanında yeniden çalıştırmayın.
37. dosya tekrar çalıştırılabilir değildir. API açılışta SQL çalıştırmaz veya
`create_all` çağırmaz. Ayrı demo başlatıcısı kurulum günlüğünü denetler ve yalnızca
eksik adımları uygular. SQL 01–40 demo kurulumu yedeklenerek 01–44'e yükseltildi;
eski kayıtlar/durumlar korundu. `.env` ve demo dışındaki veritabanları değiştirilmedi.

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

SQL 38–40 kaynak uygunluğu ve görev geçişlerini veritabanında da korur.
Firma yetkisi, kurye rolü ve saat çakışması servis sorumluluğundadır.
SQL 41 ile görev `completed` olduğunda randevu da aynı transaction'da
`completed` olur. SQL 42 randevu iptalinde `assigned` görevi iptal eder;
başlamış veya tamamlanmış görevin randevusunun iptalini reddeder. API sipariş,
randevu ve görev kilitlerini bu sırayla alır ve güncel değerleri okur.

Normal teslimat ve geri teslim görevlerini yalnızca atanmış aktif kurye
başlatabilir ve tamamlayabilir. Başlatıldığında sipariş normal teslimatta
`out_for_delivery`, geri teslimde `returning` olur. Başlamış görevi firma
yetkilisi iptal ederse sipariş sırasıyla `ready_for_delivery` veya
`return_scheduled` durumuna döner. Onaylı randevu yeniden atama için kalır.
Kurye tamamladığında görev ve randevu kapanır. Sipariş kalıcı müşteri teslim
onayını bekler. Genel sipariş durum ucu bu çıkış ve kapanış geçişlerini kapalı tutar.

İş kurallarına aykırı atamalar 409, yetkisiz işlemler 403, bulunamayan/gizlenen
kayıtlar 404, geçersiz istek gövdeleri 422 döner. SQL iş kuralı (`P0001`),
serialization (`40001`) ve deadlock (`40P01`) hatalarında transaction geri
alınır ve 409 döner; bilinmeyen veritabanı hataları gizlenmez.

## Fiziksel alım ve demo bağlamı

`GET /api/transport-tasks/{task_id}/context` görev detayındaki yetkilerle
randevu adresini, siparişi ve saat aralığını döndürür. `can_record_delivery`
ve `can_record_return` ilgili teslimat türünde yalnızca atanmış aktif kurye
için doğru değerini alır.

`POST /api/transport-tasks/{task_id}/complete-pickup` için görev `in_progress`,
randevu `confirmed`/`pickup`, sipariş `pickup_scheduled` olmalıdır. Yetkili firma
sahibi/yöneticisi veya atanmış aktif kurye işlemi yapabilir. Sipariş → randevu →
görev kilitleri altında görev/randevu `completed`, sipariş `picked_up` olur.
Üç kayıt aynı transaction'dadır; SQL 41 hatasında tamamı ve SQL 43 geçmişi
geri alınır. Eşzamanlı iki tamamlama çağrısında yalnızca biri başarılı olur.
İşlem ödeme veya yıkama onayı oluşturmaz.

## Durum geçmişi

`GET /api/transport-tasks/{task_id}/history?offset=0&limit=100`

Görev detayındaki yetkiler geçerlidir: ilgili firmanın sahibi/yöneticisi/operasyon
personeli veya göreve atanmış aktif kurye okuyabilir. Başka firma, başka kurye
ve üyeliği kaldırılmış kurye için 404 döner. `limit` 1–200, `offset` sıfır veya
pozitiftir. Kayıtlar `id` artan sırada döner; erişilebilir görevde kayıt yoksa
boş liste döner.

```json
[
  {"id": 1, "task_id": 5, "old_status": null, "new_status": "assigned", "changed_at": "2026-11-15T12:00:00Z"},
  {"id": 2, "task_id": 5, "old_status": "assigned", "new_status": "in_progress", "changed_at": "2026-11-15T12:10:00Z"}
]
```

Geçmişi yalnızca SQL 43 tetikleyicisi üretir; servis ikinci bir kayıt yazmaz.
Geçmiş ekleme/değiştirme/silme API'si yoktur. SQL koruması UPDATE, DELETE ve
TRUNCATE işlemlerini reddeder. 43 kurulmadan önceki görevler için geçmiş
uydurulmaz veya geriye dönük doldurulmaz. `changed_at` olay zamanıdır; geçmiş
tablosunda değiştiren kullanıcı alanı bulunmadığı için bu API aktör bilgisi sunmaz.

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
  ../.venv/bin/python -m pytest -q --tb=short
```

Bu testler `DATABASE_URL` kullanmaz. Her çalışmada benzersiz bir test veritabanı
oluşturur, yerel Git'teki `60839d3488595e8c6542a796006917d40860a4ae`
commitinden 01–44 SQL dosyalarını kurar ve
sonunda yalnızca kendi oluşturduğu veritabanını kaldırır. Gerçek SQL tetikleyicileri,
bileşik yabancı anahtarlar, kısmi benzersiz indeks, model alan/tip uyumu,
katalog seedinin tekrar çalıştırılması ve eşzamanlı atama yarışları doğrulanır.
Yeni regresyonlar görev/randevu tamamlama atomikliğini, iptal/başlatma yarışını,
durum geçmişinin değiştirilemezliğini ve Türkçe görünüm etiketlerini doğrular.
SQLite testleri geçmiş okuma/yetki/paginasyonunu kontrol eder; SQL tetikleyicisi
kanıtı PostgreSQL testlerinden gelir.
Ortam değişkeni yoksa bu testler atlanır.

15 Kasım 2026 demo ve backend birleşik doğrulaması: ayrı PostgreSQL 16 kümesi ve
SQL 01–44 ile tam backend paketi **301 passed, 1 warning**. Uyarı mevcut
Starlette/httpx deprecation uyarısıdır. Yükseltme regresyonu SQL 01–40'taki
mevcut kayıtlarla 41–44'ün eklenmesini, tekrar çalıştırmayı ve hash uyuşmazlığında
durmayı sınar. Eski görevler için sahte geçmiş üretilmez. Alım tamamlama hatasında
görev/randevu/sipariş/geçmiş geri alma ve eşzamanlılık da doğrulandı.

`test_backend_workflow_postgresql.py`, gerçek HTTP çağrılarıyla kullanıcı kaydı,
kurye üyeliği/girişi, araç oluşturma, müşteri talebi, karşı taraf onayı, görev
atama/başlatma/tamamlama ve randevunun müşteriye `completed` görünmesini doğrular.
Geçmişte her geçişin bir kez kaydedilmesi, açık görev varken kurye rolünün
kaldırılamaması ve rol kaldırıldıktan sonra eski token'ın geçmişe erişememesi de
aynı senaryodadır. Genel durum API'sinde sipariş/ödeme durumu değişmez. Randevu iptali testinde servis
ve SQL 42'nin geçmiş kaydını çoğaltmadığı ayrıca kontrol edilir.

## GitHub takibi

- [#24 — Taşıma görevi API'si ve PostgreSQL doğrulaması](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/24):
  bu uyarlamanın karşılıklı incelemesi ve firma paneli entegrasyonu.
- [Backend PR #1](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/pull/1):
  `beyza → develop` backend değişiklikleri.
- [#25 — Randevu oluşturma ve karşılıklı onay akışı](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/25):
  PR #26 kaynağı `f998705`, commit geçmişi korunarak yerel `beyza` dalına birleştirildi.
- [#27 / PR #28 — Personel ve araç yönetimi](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/pull/28):
  kaynak `570efa0`, commit geçmişi korunarak yerel `beyza` dalına birleştirildi.
- [#17 — SQL–backend sözleşmesi](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/17)
  ve [#18 — SQL lojistik tasarımı](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/18):
  daha geniş koordinasyon ve veri bütünlüğü kapsamı.

15 Kasım ilk GitHub kontrolünde SQL dalı `60839d3`, mobil dal `85d844a`,
demo dalı `01cc280` seviyesindeydi. PR #1, #19, #22, #23, #26, #28 ve #30
açıktı; `develop` `ecc7293` seviyesindeydi. Selma'nın
[PR #30 incelemesinde](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/pull/30#pullrequestreview-5907155609)
müşteri uygulaması için `selma` dalının esas alınması kararı kayıtlıdır.
Demo Flutter dosyaları entegrasyon sırasında bu sürümün üzerine geçirilmemelidir.

Yerel `beyza/6d5d912` ve `gamze/60839d3`, commit geçmişleri korunarak demo
entegrasyonuna alındı. Selma'nın güncel müşteri uygulaması ve demo alım uçları
korundu. Gerçek demo SQL 01–44'e yükseltildi; smoke sipariş #5 ile görev,
randevu, sipariş ve üç geçmiş kaydını doğruladı. Kaynak dallar ve `develop`
bu entegrasyonda değiştirilmedi. Koordinasyon ve teslim planı [#35](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/35)
üzerindedir. Sıradaki geliştirme firma tesis kontrolü/teklif akışıdır;
fotoğraf/kanıt bütünlüğü ve gerçek ödeme/teslimat işleri #16/#17/#9 ile devam eder.
