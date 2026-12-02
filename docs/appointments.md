# Randevu ve saat aralığı API rehberi

[#25](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/25) kapsamında
müşteri veya firma randevu talep eder; karşı taraf onaylar/reddeder. Onaylı
randevu [taşıma API'sine](backend-logistics.md) bağlanır. Taslağın 11, 15.2, 22,
26.3 ve 30. maddeleri esas alınır. Güncel SQL sözleşmesi `gamze/60839d3`
SQL 01–44'tür; randevu tabloları 34–35, görev/randevu korumaları 37–42
adımlarındadır. Şema bu geliştirmede değiştirilmez; uygulama SQL
dosyalarını mevcut veritabanında otomatik çalıştırmaz.

## Taraf ve yetki tablosu

Tüm istekler `Authorization: Bearer <access_token>` gerektirir. Aktif kullanıcı,
müşteri için veritabanındaki `customer` rolü, firma için aktif sahiplik/üyelik ve
`vendor_owner`, `vendor_manager` veya `operations_staff` görevi kontrol edilir.
Token'daki rol tek başına yeterli değildir. Kurye randevu yönetemez; kendi
taşıma görevini mevcut taşıma API'sinde yürütür.

| İşlem | Sipariş müşterisi | Yetkili firma tarafı |
| --- | --- | --- |
| Randevu geçmişi | Kendi siparişi | Kendi firmasının siparişi |
| Talep açma | Kaynak `customer` | Kaynak `vendor` |
| Müşterinin talebini onay/ret | İzin yok | İzin var |
| Firmanın talebini onay/ret | İzin var | Başka çalışan dahil izin yok |
| Bekleyen/onaylı randevuyu iptal | Taşıma başlamadıysa | Taşıma başlamadıysa |
| Alternatif saat | Taşıma başlamadıysa | Taşıma başlamadıysa |
| Saat aralığı/kapasite yönetimi | İzin yok | İzin var |

Aynı kullanıcı iki tarafla ilişkili olsa bile kendi talebini onaylayamaz.
Başka müşterinin/firmanın siparişi ve randevusu 404 ile gizlenir.

## Saat aralıkları

Firma `POST /api/vendor-time-slots/vendor/{vendor_id}` çağırır:

```json
{
  "slot_type": "pickup",
  "starts_at": "2030-06-10T10:00:00+03:00",
  "ends_at": "2030-06-10T12:00:00+03:00",
  "max_appointments": 3,
  "notes": "Firma içi operasyon notu"
}
```

Örnek tarihi gelecekteki planınıza uyarlayın. Saat dilimi zorunludur; bitiş
başlangıçtan sonra, kapasite pozitif olmalıdır. Aynı firma/tür/saat penceresi
ikinci kez oluşturulamaz.

`GET /api/vendor-time-slots/vendor/{vendor_id}?slot_type=pickup` gelecekte başlayan,
aktif ve boş kapasitesi olan aralıkları döndürür. Yanıttaki `remaining_capacity`
kalan rezervasyon sayısıdır; firma içi notlar bu listede gösterilmez. Yetkili
firma kullanıcısı `include_unavailable=true` ile geçmiş/pasif/dolu aralıkları da
görebilir. Listeleme rezervasyon garantisi değildir; son kontrol talepte yapılır.

`PATCH /api/vendor-time-slots/{slot_id}` ile kapasite, aktiflik ve not değişir:

```json
{"max_appointments": 4, "is_active": false}
```

Firma, tür ve başlangıç/bitiş değiştirilemez; yeni pencere için yeni kayıt açılır.
SQL ile uyumlu olarak `requested`, `confirmed`, `completed` kapasite tüketir;
`cancelled`, `rejected` tüketmez. Kapasite mevcut rezervasyonun altına indirilemez.
Pasifleştirme yeni talep ve bekleyen talebin onayını engeller; önceden onaylanan
randevu/görevleri otomatik iptal etmez.

## Randevu talebi ve adres

`POST /api/appointments/`:

```json
{
  "order_id": 1,
  "appointment_type": "pickup",
  "time_slot_id": 5,
  "address_id": 1,
  "notes": "Gelmeden önce arayın."
}
```

201 yanıtındaki durum `requested` olur. Firma siparişten, talep eden kullanıcı
kimlikten, `proposal_source` doğrulanan taraftan alınır. Onaylayan kişi ve zaman
boştur; istemci bu korumalı alanları gönderemez.

Saat aralığı siparişin firması ve türüyle, adres aynı sipariş ve adres türüyle
eşleşmelidir. `address_id` verilmezse ilgili türün sipariş adresi kullanılır.
Geri teslimatta henüz `return` adresi yoksa siparişteki `delivery` adresinden
bağımsız bir kopya oluşturulur; orijinal adres değiştirilmez. Yeni bir serbest
adres düzenleme endpointi bu kapsamda yoktur.

| Tür | Talep/onay/alternatif için sipariş aşaması |
| --- | --- |
| `pickup` | `pending`, `pickup_scheduled` |
| `delivery` | `ready_for_delivery` |
| `return` | `price_rejected`, `return_scheduled` |

Aynı sipariş ve türde açık veya tamamlanmış randevu varken ikinci talep açılamaz.
Başlamış taşımanın yerine yeni randevu planlanamaz.

## Onay, ret ve taşıma

Karşı taraf `PATCH /api/appointments/{appointment_id}/status` çağırır:

```json
{"status": "confirmed"}
```

Onaylayan kullanıcı ve zaman saklanır; PostgreSQL'de onay zamanını SQL 35
tetikleyicisi belirler. Kaynaklar, saat, kapasite ve sipariş aşaması tekrar
kontrol edilir. Ret için `rejected` kullanılır; yalnızca bekleyen talep karşı
tarafça reddedilebilir. Onaylanan talep geri reddedilemez.

Onaylı randevuya firma `POST /api/transport-tasks/` ile görev atar:

```json
{"appointment_id": 12, "staff_id": 5, "vehicle_id": 2}
```

Bu randevu API'si doğrudan `completed` durumuna geçiş sunmaz. Taşıma görevinin
`completed` olması, SQL 41 ile bağlı randevuyu aynı transaction'da tamamlar.
Görev geçmişi SQL 43 tarafından kaydedilir ve yetkili kullanıcılarca
`GET /api/transport-tasks/{task_id}/history` üzerinden okunur.
Teslimatı SMS/QR/imza ile doğrulama ayrı operasyon kapsamıdır.

## İptal ve atomik alternatif

Her iki taraf da `status=cancelled` gönderebilir. Randevuya atanmış ama
başlamamış görev aynı transaction'da iptal edilir. Görev `in_progress` veya
`completed` ise randevu iptal edilemez/taşınamaz.

`POST /api/appointments/{appointment_id}/reschedule`:

```json
{"time_slot_id": 6, "notes": "Önerilen yeni saat"}
```

Eski randevu ve başlamamış görevi iptal edilir; aynı sipariş/tür/adreste yeni
`requested` kayıt oluşturulur. Öneriyi yapan taraf yeni talebin kaynağıdır;
karşı tarafın yeniden onayı gerekir. Eski saat, kimlik, onaylayan kişi/zaman ve
atama kaydı korunur. Hedef saat dolu/pasif/geçmiş/başka firmaya aitse bütün işlem
geri alınır; eski randevu ve görev kullanılabilir kalır. Not gönderilmezse eski
not korunur; `null` gönderilirse yeni not boş bırakılır.

Geçmiş sipariş listesinde saklanır. Şemada ayrı alternatif-zinciri alanı veya
tüm durum değişikliklerini kaydeden genel audit trail bulunmaz; bu modül bunları
eklemez. Geri teslim randevusu karşılıklı onaylandığında sipariş
`return_scheduled` olur. Başlamadan iptal edilir veya başka saat önerilirse
sipariş `price_rejected` aşamasına döner.

## Listeleme ve hata sözleşmesi

- `GET /api/appointments/{appointment_id}`: müşteri veya yetkili firma tarafı.
- `GET /api/appointments/order/{order_id}`: iptal/ret dahil sipariş geçmişi.
- `GET /api/appointments/vendor/{vendor_id}?status=requested`: firma yönetimi;
  durum filtresi isteğe bağlıdır.

Listeler `offset` ve en fazla 200 olan `limit` ile sayfalanır. 401 token,
403 hesap/yetki, 404 bulunamayan/gizlenen kaynak, 409 kapasite/durum/ilişki
çakışması, 422 istek alanı/tarih doğrulaması içindir. 409 sonrasında istemci
güncel müsaitliği ve randevuyu yeniden okumalıdır.

## Testler ve GitHub

```bash
cd backend
../.venv/bin/python -m pytest -q
```

Gerçek PostgreSQL için ayrı test sunucusunda veritabanı oluşturma yetkisi olan
test kullanıcısını belirtin:

```bash
git fetch origin
cd backend
TEST_POSTGRES_ADMIN_URL=postgresql://TEST_USER@localhost:TEST_PORT/postgres \
  ../.venv/bin/python -m pytest -q
```

Testler uygulamanın `DATABASE_URL` veritabanını kullanmaz; kendi oluşturdukları
benzersiz geçici veritabanlarını sonunda kaldırır. `60839d3` commitinin SQL
01–44 kaynakları yerel Git'ten okunur. Token/sahiplik, taraf onayı, adres/aşama,
iptal ve geri alma testlerine ek olarak PostgreSQL'de son kapasite, mükerrer
sipariş talebi, karşılıklı saat değiştirme, kapasite azaltma ve taşıma
başlatma/iptal yarışları doğrulanır.

14 Kasım 2026 doğrulaması: SQL 01–38 ile tam paket **205 passed, 1 warning**.
Yeni randevu kapsamı 61 API testi ve 10 gerçek PostgreSQL testidir; mevcut
regresyonlar bu toplamın içindedir. Uyarı mevcut Starlette/httpx deprecation
uyarısıdır. Bu sonuçlar mobil/firma panelinin uçtan uca entegrasyonunun veya
gerçek ödeme sağlayıcısının tamamlandığı anlamına gelmez.

15 Kasım 2026'da `beyza` üzerinde personel/araç ve görev geçmişiyle birlikte
SQL 01–44 doğrulaması: **271 passed, 1 warning**. Kaynak `f998705` commitinin
geçmişi yerel birleştirmede korundu. Birleşik HTTP akışı ve doğrulama kapsamı
[lojistik rehberinde](backend-logistics.md) açıklanır.

İş dalı `feat/appointments-approval`, bağımlılık tabanı `beyza/fbcf7f2`'dir.
`develop` bu tabanı henüz içermediği için yeni PR başlangıçta `beyza` dalını
hedefler; ana backend PR #1 entegre edildiğinde hedef ekipçe yeniden
değerlendirilir. Mobil/firma paneli ekranları bu geliştirmede değiştirilmedi.
İstemci entegrasyonu #9, SQL incelemesi #17/#19 ile takip edilir; #25 karşılıklı
inceleme ve entegrasyon tamamlanana kadar açık kalır.
