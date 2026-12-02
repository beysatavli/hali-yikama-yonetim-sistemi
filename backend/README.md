# Backend ve API

Birleşik sunum sürümü kökteki `database/` dizininde bulunan SQL 01–75
şemasını kullanır. Demo başlatıcısı önce SQL 01–71 ve `backend/sql/`
dizinindeki beş uygulama adımını, ardından SQL 72–75'i ve
`backend/sql/pickup_item_counts.sql`, `backend/sql/carpet_texture.sql` ve
`backend/sql/order_item_stain_treatment.sql` ve
`backend/sql/vendor_facility_locations.sql` ve SQL 76 için
`backend/sql/carpet_profiles_preorder_media.sql` adımlarını uygular. Kurulu demo
veritabanında dosya özetleri doğrulanır ve yalnızca yeni adımlar uygulanır.

`beyza` dalını tek başına çalıştırırken `BACKEND_SQL_DIR` değişkeni için
[Gamze 7c50d89](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/commit/7c50d8969d799121ab21342ab0b4fee5213b2a66)
commit'indeki SQL 01–71 dizinini kullanın. SQL 72–75'in sunumla uyumlu hâli
birleşik sunum dalındaki `database/` dizinindedir.

`backend/.env.example` dosyasındaki API ayarlarını yerel ortama uygulayın.
`TEST_POSTGRES_ADMIN_URL` için veritabanı oluşturma yetkisi olan ayrı bir
yerel PostgreSQL test sunucusu kullanın. Testler kendi geçici veritabanlarını
kurup kaldırır.

```bash
cd backend
python -m pytest -q
uvicorn app.main:app --reload
```

OpenAPI sözleşmesi `/docs` adresindedir. Müşteri teslim onayı normal siparişi
`delivered`, ret sonrası geri teslimi `returned` durumuna taşır. Komisyon ve
hakediş API uçları yöneticiye okuma erişimi sağlar.

API istek günlüğü HTTP yöntemini, uç şablonunu, durum kodunu ve süreyi
Uvicorn günlüklerine yazar. Tanımlanamayan uçlar ortak bir etiketle kaydedilir.

Yeni yerel demo verisinde Moda Halı Bakım öne çıkar, `DEMO10` kodu %10 indirim
sağlar ve Kahve lekesi için adet tarifesi bulunur. Destek bilgileri kurgusaldır
ve bakım modu başlangıçta kapalıdır. Yeniden kurulum mevcut ayarları korur.
Kadıköy fiyat karşılaştırmasında Moda Halı Bakım ve Cadde Halı Bakım seçilebilir.
6 m² yün halı için ilk firma 840 TL, ikinci firma alım ve teslim ücretleri
dahil 790 TL ön fiyat gösterir.

## Alımda halı adedi doğrulaması

Kurye ekranı önce `GET /api/transport-tasks/{task_id}/context` yanıtındaki
`order_item_count` değerini gösterir. Kuryenin saydığı adet
`POST /api/transport-tasks/{task_id}/complete-pickup` adresine
`{"picked_up_count": 2}` gibi JSON gövdesiyle gönderilir.

Adetler eşleştiğinde sistem alımı tamamlar ve adet, işlemi yapan kullanıcı
ve kayıt zamanını görevle birlikte saklar. Adetler uyuşmadığında API
`409` döndürür ve alım açık kalır. Aynı adetle yinelenen doğrulama
mevcut sonucu döndürür. Önceki ekranların gövdesiz çağrıları çalışmaya
devam eder ve bu alımlarda `pickup_count` alanı `null` döner.

## Durum geçmişi ve sipariş incelemesi

| Erişim | Yöntem ve yol |
| --- | --- |
| Sipariş sahibi | `GET /api/orders/{order_id}/history` |
| Platform yöneticisi | `GET /api/admin/orders/{order_id}/timeline` |
| Platform yöneticisi | `GET /api/admin/orders/{order_id}/photos/{photo_id}/content` |
| Platform yöneticisi | `GET /api/admin/payments/{payment_id}/history` |
| Platform yöneticisi | `GET /api/admin/refunds/{refund_id}/history` |
| Platform yöneticisi | `GET /api/admin/finance/payouts/{payout_id}/history` |
| Platform yöneticisi | `PATCH /api/admin/orders/{order_id}/cancel` |

Yönetici iptali `reason` alır. Alım başlamadan önce siparişi, varsa açık
alım randevusunu ve atanmış görevi aynı işlemde iptal eder.

Geçmiş listeleri `offset` ve `limit` ile en yeniden eskiye sayfalanır.
Zaman çizelgesi sipariş durumlarını, halı gözlemlerini ve ölçümlerini, teklif
kararlarını, ödeme ve iade adımlarını, taşıma ve QR teslim kanıtlarını,
kalite kontrolü ve şikâyet adımlarını içerir. Fotoğraf içeriği aynı sipariş
kimliğiyle ve yetkili yönetici oturumuyla okunur. Doğrulanmış tahsilat
`kind=payment`, ödeme denemesinin geçişleri `kind=payment_status` olarak gelir.
`kind=ai_analysis` olayında `reference_id` analiz edilen fotoğrafın kimliğidir.
`details` model adını, sürümünü ve varsa doğrulanmış analiz sonucunu içerir.
`kind=customer_declaration` olayında her halının siparişteki ilk beyanı
`details` içinde gelir.

Herkese açık firma liste, detay ve keşif yanıtlarında `average_rating` ve
`review_count` bulunur. Henüz değerlendirme yoksa ortalama `null`, adet
`0` olur. Keşifte `sort_by=average_rating` ve `min_average_rating` kullanılabilir.
`is_featured` alanı açık ve etkin öne çıkarma kampanyası bulunan firmaları
işaretler. Bu alan firma listeleme, detay, arama ve öneri yanıtlarında gelir.

## Firma fiyat karşılaştırması

`GET /api/vendors/compare` bir halının aynı ilçe, tür ve m² değerleriyle
2–6 seçili firmanın ön fiyatını karşılaştırır. Her firma için ayrı
`vendor_ids` sorgu alanı gönderin.

```text
/api/vendors/compare?vendor_ids=2&vendor_ids=5&district_id=10&carpet_type_id=3&area_sqm=6.5
```

Ön toplam, yıkama tarifesi × m² ile alım ve teslim ücretlerinden oluşur.
Yanıtta firmanın asgari sipariş tutarı, puanı, yorum adedi, tahmini işlem
süresi, ilk müsait alımı ve en fazla beş aktif açık kampanyası bulunur.
Ek hizmetler, leke işlemleri, kampanya indirimleri ve koşullu geri teslim
ücreti sonraki sipariş adımlarında hesaplanır. Asgari tutarın altında kalan
satırlar `below_minimum` ile işaretlenir. İlçeye hizmet vermeyen veya aktif
tarifesi bulunmayan firmalar `unavailable_vendor_ids` alanında listelenir.

## Ön fiyatta leke çıkarma

`POST /api/orders/preview` ve `POST /api/orders/with-estimate` isteklerinde
ilgili halının `items` kaydına `stain_treatment_requested: true` ve en az bir
`stains` kaydı gönderin. Müşteri bu seçimi sipariş formunda açabilir.
Seçim atlanırsa leke bilgisi müşteri beyanı olarak kaydedilir.

Sunucu seçili firmanın aktif leke tarifesini her halı ve leke türü için ayrı
bir `stain_treatment` kalemine dönüştürür. Aynı türdeki adetler toplanır.
`per_stain` toplam adedi, `per_sqm` halının beyan edilen alanını kullanır.
`per_carpet` ve `fixed` her halı ve leke türü için bir kez uygulanır.
Aktif tarife bulunamadığında ilgili tür `stain_tariff_unavailable` uyarısıyla
gösterilir. Talep bu durumda da sipariş halısında saklanır.

Tür bazlı leke seçimi, aynı halıdaki genel profesyonel veya yoğun leke
hizmetiyle birlikte gönderilirse API `422` döndürür. Tarife değişirse eski
önizleme kodu `409` alır. Kaydedilmiş ön fiyat tesis kontrolünden sonra
ayrıca onaylanan kesin teklifin yanında geçmişte korunur.

Ön fiyat yanıtındaki `service_terms.text` metnini müşteriye gösterin.
Müşteri kabul ederse sipariş oluştururken `preview_token` ile birlikte
`service_terms.version` değerini `terms_version` alanında gönderin.
`GET /api/orders/{order_id}/policies` kabul edilen metni ve kabul zamanını döndürür.

## Firma yorumları ve moderasyon

| İşlem | Yöntem ve yol |
| --- | --- |
| Teslim edilen siparişe değerlendirme yaz | `POST /api/orders/{order_id}/review` |
| Kendi değerlendirmene fotoğraf yükle | `POST /api/orders/{order_id}/review/photos` |
| Yayımdaki yorumları ve firma cevaplarını listele | `GET /api/vendors/{vendor_id}/reviews` |
| Yayımdaki yorumun fotoğrafını aç | `GET /api/review-photos/{photo_id}/content` |
| Firma cevabı yaz veya güncelle | `PUT /api/vendors/{vendor_id}/reviews/{review_id}/reply` |
| Yorum bildir | `POST /api/vendors/{vendor_id}/reviews/{review_id}/reports` |
| Yönetici yorum listesi | `GET /api/admin/reviews?hidden=true` |
| Yönetici olarak yorum fotoğrafını incele | `GET /api/admin/review-photos/{photo_id}/content` |
| Yorumu gizle veya geri yayımla | `PATCH /api/admin/reviews/{review_id}/moderation` |
| Yorum bildirimlerini incele | `GET /api/admin/review-reports?status=pending` |
| Bildirimi sonuçlandır | `PATCH /api/admin/review-reports/{report_id}` |

Genel `rating` alanı 1–5 yıldızdır. İsteğe bağlı `criterion_ratings` dizisinde
her ölçüt bir kez, `criterion` ve `rating` alanlarıyla gönderilebilir.
Ölçüt kodları `cleaning_quality`, `stain_removal`, `staff`,
`on_time_delivery` ve `price_performance`. Eski yorumlar ölçüt puanı ve
fotoğraf için boş dizi döndürür.

Fotoğrafı yorum kaydedildikten sonra `multipart/form-data` biçiminde `file`
alanıyla yükleyin. Her yorum için en fazla beş JPEG, PNG veya WebP fotoğraf
kabul edilir. Dosya başına sınır 10 MiB. Aynı görsel yeniden gönderildiğinde
mevcut kayıt döner. Görseller yayımlanmadan önce JPEG'e dönüştürülür ve
konum gibi dosya üst verileri çıkarılır. Yayımdaki fotoğraflar herkese açık
yorumla birlikte görünür. Mobil yükleme ekranında bunu kullanıcıya belirtin.
Gizlenen yorumların görselleri yalnızca yönetici fotoğraf ucundan açılır.
Fotoğraflar `MEDIA_ROOT` altındaki `review-photos` dizinine yazılır.

Firmanın sahibi veya yetkili yöneticisi `body` alanıyla yorum başına bir cevap
kaydedebilir. Aktif kullanıcılar `reason` alanıyla yayımdaki bir yorumu bildirebilir.
Aynı kullanıcının aynı bildirimi tekrarlaması mevcut kaydı döndürür.

Platform yöneticisi `hidden` ve `reason` alanlarıyla yorumun görünürlüğünü
değiştirir. Gizlenen yorum ve cevabı açık listeden çıkar. Firma puanı ve yorum
adedi yayımdaki kayıtlar üzerinden hesaplanır. Yönetici bildirimi
`status: "resolved"` veya `status: "dismissed"` ve `resolution` ile kapatır.
Görünürlük ve bildirim kararları denetim kaydına eklenir.

Demo başlatıcısı `backend/sql/vendor_review_moderation.sql` dosyasını
uygulayarak mevcut yorumlara cevap ve moderasyon desteği ekler. Ölçüt puanları
ve fotoğraf bağlantıları için `database/74_review_management.sql` tabloları kullanılır.

## Firma sipariş ayrıntısı

Aktif firma sahibi, yönetici, operasyon personeli veya kalite kontrol
görevlisi `GET /api/orders/vendor/{vendor_id}/{order_id}` ile firmanın bir
siparişini, adreslerini ve beyan edilen halı bilgilerini alabilir. Yanıt
mevcut sipariş listesiyle aynı kayıt biçimini kullanır. Erişilemeyen firma
ve başka firmaya ait sipariş için 404 döner.

Panel fiziksel kontrol geçmişini
`GET /api/inspections/order-item/{order_item_id}` üzerinden,
teklifleri `GET /api/quotes/order/{order_id}` üzerinden okuyabilir.
Yıkama ve kalite için firma operasyon kuyruğu ve halı kalite kayıtları
ayrı yetkili uçlardadır.

## Tesiste halı QR takibi

Bir halının etiketi `GET /api/order-items/{order_item_id}/qr` ile
yetkili oturumdan PNG olarak alınır. Okuyucu
`hali-yikama:order-item:<UUID>` biçimini doğrular ve UUID bölümünü
`GET /api/order-items/by-code/{tracking_code}` ucuna gönderir.

Yanıtın üst düzeyinde halı kimliği, sipariş ve firma kimlikleri,
beyan edilen tür ve ölçüler ile siparişin güncel `status` alanı bulunur.
Aynı firmanın aktif sahibi, yöneticisi, operasyon veya kalite kontrol
personeli için ek olarak `facility` döner.

| Alan | İçerik |
| --- | --- |
| `customer_name` | Siparişi veren müşterinin adı |
| `carpet_type_name` | Son fiziksel kontroldeki tür. Kontrol öncesinde beyan edilen tür. |
| `inspection` | Son ölçüm ve kondisyon bilgileri. Kontrol öncesinde `null`. |
| `requested_extra_services` | Müşteri talepleri. Her kayıtta hizmet kimliği, adı ve müşteri notu bulunur. |
| `accepted_quote_id` ve `accepted_extra_services` | Müşterinin kabul ettiği kesin teklif ve bu halıya ait ek hizmet kalemleri. Kabul öncesinde `null` ve boş liste. |
| `evidence` | Bu halıya ait `photos`, `stains`, `damages` ve `links`. |

Fotoğrafların `content_url` adreslerini aynı yetkili oturumun Bearer token'ıyla
açın. Başka firmanın etiketi `404` döndürür. Müşteri ve atanmış kurye
mevcut takip alanlarını almaya devam eder. `status` siparişin iş akışı
durumudur.

## Halı bazında kalite kontrol

`POST /api/order-items/{order_item_id}/quality-checks` kalite aşamasında halının
kontrol sonucunu SQL 61'deki `quality_control_records` tablosuna ekler. Aktif
firma sahibi, yönetici veya kalite kontrol görevlisi kayıt açabilir. İşlemi yapan
kullanıcı ve kayıt zamanı sistemden alınır.

```json
{
  "overall_result": "rework_required",
  "odor_result": "acceptable",
  "moisture_result": "damp",
  "physical_condition_result": "unchanged",
  "rework_reason": "Halı yeniden kurutulmalı."
}
```

`GET /api/order-items/{order_item_id}/quality-checks?offset=0&limit=25` aynı
firmanın yetkili personeline yeni kayıttan eskiye kontrol geçmişini verir.
Her deneme ayrı kayıt oluşturur. Yeniden işlemden sonraki kontrol önceki
sonucu korur. Sipariş aşamalarını mevcut sipariş durum API'si yönetir.

Paketleme durumu için operasyondaki her halının son kalite kontrolüne
`passed` kaydedilmesi gerekir. Yeniden işlemden sonra son kalite aşamasında
girilen kayıtlar kullanılır. Operasyon kuyruğundaki `carpets[].quality_result`
sonucu gösterir. Uygun hale gelince `allowed_next_statuses` alanına
`packaged` eklenir. Durum güncelleme ucu da aynı kuralı uygular.

## Halı bazında teslim kanıtı

1. Sipariş sahibi `POST /api/order-items/{order_item_id}/delivery-qr` ile
   aktif teslim veya geri teslim görevi için 5 dakika geçerli bir QR üretir.
   Yanıtta `transport_task_id`, `qr_payload` ve `expires_at` bulunur.
2. Atanmış aktif kurye `POST /api/transport-tasks/{task_id}/delivery-confirmations`
   isteğinde okuduğu `qr_payload` değerini gönderir. API imzayı, süreyi, görevi,
   müşteriyi ve halıyı doğrular. SQL 62 her görev ve halı için bir kanıt saklar.
   Süresi içinde aynı kodla tekrar istek mevcut kaydı `200` ile döndürür.
3. Sipariş sahibi veya göreve erişebilen firma yetkilisi
   `GET /api/transport-tasks/{task_id}/delivery-confirmations` üzerinden kanıtı
   okuyabilir. Veritabanında taranan kodun özeti saklanır.

Teslim veya geri teslim sonrası sipariş kapanışı mevcut müşteri onayıyla
gerçekleşir.

## Kampanyalar ve indirim önizlemesi

Firma sahibi ve yöneticisi `/api/vendors/{vendor_id}/campaigns` üzerinden
kendi indirim kampanyalarını yönetir. Aktif platform yöneticisi
`/api/admin/campaigns` üzerinden platform veya firma kampanyaları oluşturabilir,
onaylı firmaları öne çıkarabilir. `GET /api/admin/campaigns` isteğinde `q` ile
ad, kod veya açıklama aranır. `status` ile `draft`, `active`, `paused` veya
`ended` durumları filtrelenir. Taslak `PUT /{campaign_id}` ile düzenlenir.
Yayınlama, duraklatma ve bitirme işlemleri `PATCH /{campaign_id}/status` üzerinden
yapılır. Kodsuz ve geçerli kampanyalar `GET /api/vendors/{vendor_id}/campaigns/active`
ile listelenir.

Sipariş sahibi `POST /api/orders/{order_id}/campaign-preview` isteğinde
`campaign_code` veya kodsuz kampanya için `campaign_id` gönderir. Sunucu
kayıtlı teklif tutarını, asgari koşulu, indirim üst sınırını ve SQL 67 kullanım
limitini kontrol eder. Yanıt kuruş hassasiyetinde bilgilendirme amaçlı bir
`projected_total_amount` verir. Müşteri güncel kesin teklifi kabul ederken
`POST /api/quotes/{quote_id}/decision` gövdesinde aynı kampanyayı ve onayladığı
net tutarı gönderir.

```json
{
  "decision": "accepted",
  "campaign": {"campaign_code": "YAZ-10", "expected_total_amount": "417.30"}
}
```

Kodsuz kampanya için `campaign_code` alanı yerine `campaign_id` kullanılır.
Sunucu indirimi yeniden hesaplar. Kampanya kullanımı ile kesin teklif kararı
aynı işlemde kaydedilir. Kabul edilmiş kararın `total_amount` değeri net
tutardır. Yanıtta ayrıca `base_amount`, `campaign_discount_amount` ve
`campaign_id` alanları bulunur. Ödeme denemeleri bu sabit net tutarı kullanır.
Başarısız ödeme sonrası kampanya ayrılmış kalır ve doğrulanmış başarılı
ödemede `applied` durumuna geçer. Mevcut kullanım kaydı
`GET /api/orders/{order_id}/campaign-redemption` ile okunur.

Bu akışta ödeme için pozitif bir net tutar gerekir.
Yeni kurulum ve yükseltmede SQL 01–68 ile uygulama SQL'lerinden
`backend/sql/campaign_quote_amount.sql` uygulanır. Demo başlatıcısı
adımı kurulum günlüğü üzerinden sırasıyla çalıştırır.

## Firma evrakları

Bu API, `database/65_vendor_documents.sql` uygulandıktan sonra kullanılabilir.
Firma sahibi başvuru sırasında evrak yükleyebilir. Onaylı firmaların aktif
yöneticileri de kendi firmalarının evraklarına erişebilir. İnceleme için aktif
platform yöneticisi yetkisi gerekir.

| İşlem | Yöntem ve yol |
| --- | --- |
| Evrak yükle | `POST /api/vendors/{vendor_id}/documents` |
| Firma evraklarını listele | `GET /api/vendors/{vendor_id}/documents` |
| Firma evrakını indir | `GET /api/vendors/{vendor_id}/documents/{document_id}/content` |
| İnceleme listesini aç | `GET /api/admin/vendor-documents` |
| İnceleme için evrak indir | `GET /api/admin/vendor-documents/{document_id}/content` |
| Kararı kaydet | `PATCH /api/admin/vendor-documents/{document_id}/review` |

Yükleme `multipart/form-data` ile `file`, `document_type` ve isteğe bağlı
`valid_from` ile `valid_until` alanlarını alır. Tarih biçimi `YYYY-MM-DD`'dir.
PDF, JPEG, PNG ve WebP için dosya sınırı 10 MiB'dir. Dosyalar
`MEDIA_ROOT/vendor_documents` altında tutulur. Varsayılan kök
`backend/private_media` dizinidir. İndirme için Bearer token gerekir.

Yeni sürüm `pending` durumunda ve HTTP 201 ile döner. Son bekleyen sürüme ait
aynı dosya ve bilgilerin aynı kullanıcı tarafından yeniden gönderilmesi HTTP 200
ile mevcut sürümü döndürür. Liste isteklerinde `status`, `limit` ve `offset`
kullanılabilir. Yönetici listesinde `vendor_id` de kullanılabilir. Karar gövdesi
`status` olarak `approved` veya `rejected` alır. Ret için `review_note`
zorunludur. Yeni yüklemede eski sürümler ve kararları geçmişte tutulur.

## Yönetici işlem geçmişi

SQL 66 kurulduğunda aktif platform yöneticileri
`GET /api/admin/audit-logs` ile işlem geçmişini, `GET /api/admin/audit-logs/{log_id}`
ile tek bir kaydı okuyabilir. Liste en yeni kayıttan başlar ve
`actor_user_id`, `action_type`, `resource_type`, `resource_id`, `request_id`,
`occurred_from`, `occurred_before`, `offset` ve `limit` ile filtrelenebilir.
Zaman filtreleri saat dilimi içermelidir. Alt sınır dahildir ve üst sınır hariçtir.

Firma başvurusu ve evrak kararları, şikâyet durum değişiklikleri ve platform
yöneticisinin kampanya oluşturma, düzenleme ve durum değişiklikleri kayıt
oluşturur. API, başarılı değişiklik yanıtındaki `X-Request-ID` ile kaydı
eşleştirir. Kayıt iş değişikliğiyle aynı veritabanı işlemi içinde yazılır.
Önceki işlemler geriye dönük kaydedilmez. Karar, şikâyet ve kampanya metinleri
yerine işlem ve durum bilgileri kaydedilir.

## Sistem parametreleri

Aktif platform yöneticileri SQL 72'deki kayıtları aşağıdaki uçlarla yönetir.

| İşlem | Yöntem ve yol |
| --- | --- |
| Parametreleri listele | `GET /api/admin/system-parameters` |
| Bir parametreyi oku | `GET /api/admin/system-parameters/{parameter_key}` |
| Parametre oluştur veya güncelle | `PUT /api/admin/system-parameters/{parameter_key}` |
| Platform ayarlarını tek işlemde güncelle | `PATCH /api/admin/system-parameters/effective/platform` |
| Etkin platform ayarlarını oku | `GET /api/platform/settings` |
| Firma komisyon oranını güncelle | `PATCH /api/admin/finance/vendors/{vendor_id}/commission-rate` |
| Firma durumunu değiştir | `PATCH /api/vendors/{vendor_id}/status` |
| Kullanıcıya platform rolü ata veya geri al | `PUT /api/admin/users/{user_id}/roles/{role_code}` |

Firma durumu isteği `status` (`suspended` veya `approved`) ve `reason`
alanlarını alır. Rol isteği `assigned` ve `reason` alanlarını alır.
Üst yöneticiler bu uçtan `customer` ve `admin` rollerini yönetebilir.
Üst yönetici hesabı `python -m app.scripts.create_admin --super-admin`
komutuyla oluşturulur. Bu komuta `--phone` eklenir ve parola güvenli şekilde istenir.

Liste `category`, `is_active`, `offset` ve `limit` ile filtrelenebilir.
`PUT` gövdesi `parameter_value`, `value_type` ve isteğe bağlı `category`,
`description` ile `is_active` alanlarını alır. Değer türleri `string`,
`number`, `boolean` ve `json`. `is_active: false` ile kayıt pasife alınır.

SQL tetikleyicisi değişikliği yapan yöneticiyi ve eski/yeni değeri mevcut
işlem geçmişine yazar. Aynı gövdeyle yinelenen istek yeni kayıt üretmez.
Ham parametre listesi ve ayrıntı yalnızca aktif yöneticiye açıktır.
Herkese açık platform uç noktası şu etkin değerleri döndürür.

| SQL anahtarı | API alanı | Uygulandığı yer |
| --- | --- | --- |
| `platform.name` | `platform_name` | Mobil giriş ve destek ekranındaki platform adı |
| `platform.support_email` | `support_email` | Mobil profil ekranındaki destek e-postası |
| `platform.support_phone` | `support_phone` | Mobil profil ekranındaki destek telefonu |
| `platform.maintenance_mode` | `maintenance_mode` | Yeni sipariş alımı |
| `pricing.minimum_order_amount` | `minimum_order_amount` | Yeni siparişin ön fiyat alt sınırı |

Platform düzenleme gövdesine yalnızca değişen alanları gönderin. Pasif
veya kayıtsız anahtar varsayılan değerine döner. Destek alanları boş metinle
temizlenebilir. Genel amaçlı diğer anahtarlar yönetici kayıtlarında kalır.
API anahtarları `.env` içinde tutulur.

Bakım modu, yeni sipariş oluşturan iki uçta da `503` döndürür. Mevcut
siparişler, ödemeler, önizleme ve yönetici erişimi çalışır. Pozitif asgari
tutar kullanıldığında yeni siparişte sunucunun ön fiyatı doğrulanır. Toplam
eşik altındaysa önizleme uyarı verir ve sipariş `409` döner. Eşik sıfırken
platform genelinde alt sınır uygulanmaz.

Yönetici **Sistem Ayarları → Firma Parametreleri** altında firmaya ait
`commission_rate` değerini %0–100 aralığında düzenler. İşlem geçmişine eski
ve yeni oran yazılır. Değişiklik yeni doğrulanan ödemelerin komisyonuna
uygulanır. Oluşturulmuş komisyon kayıtları kendi oranını saklar.

## Bildirim şablonları

SQL 68 kurulduğunda aktif platform yöneticileri
`/api/admin/notification-templates` üzerinden uygulama içi bildirim, e-posta,
SMS ve push şablonlarını yönetebilir. Anahtar, kanal ve dil birlikte benzersizdir.
Şablon değişiklikleri yönetici işlem geçmişine eklenir.

| İşlem | Yöntem ve yol |
| --- | --- |
| Listele ve filtrele | `GET /api/admin/notification-templates` |
| Oluştur | `POST /api/admin/notification-templates` |
| Tek şablonu oku | `GET /api/admin/notification-templates/{id}` |
| İçeriği ve tanımı güncelle | `PUT /api/admin/notification-templates/{id}` |
| Etkinliği değiştir | `PATCH /api/admin/notification-templates/{id}/status` |
| Metni önizle | `POST /api/admin/notification-templates/{id}/preview` |

Liste `template_key`, `notification_type`, `channel`, `locale`, `is_active`,
`offset` ve `limit` alır. Oluşturmada dilin varsayılanı `tr-TR`'dir.
Güncellemede dili de gönderin. Etkinlik isteği `{"is_active": false}`
gibi bir gövde alır. SMS için başlık isteğe bağlıdır.

Başlık ve gövde içinde `$ad` veya `${ad}` ile değişken kullanılabilir.
Dolar işareti için `$$` yazın. Örneğin `{"variables": {"ad": "Deniz"}}`
önizleme isteğinde `Merhaba $ad`, `Merhaba Deniz` olarak döner.
Önizleme başlık ve gövdeyi düz metin olarak döndürür.

## Uygulama içi sipariş bildirimleri

`backend/sql/customer_workflow_notifications.sql` kurulumun son adımıdır.
Kurulu veritabanına ilave olarak uygulanır ve mevcut bildirimleri korur.
Randevu onayı, alım görevinin başlaması, tesise varış, yıkama, leke işlemi,
kurutma ve kalite aşamaları için mevcut `user_notifications` tablosuna
geçiş anında kayıt açılır. Kalite kontrolün tamamlandığı bildirimi sipariş
paketlendiğinde yazılır. Kesin teklif bildirimi fiziksel kontrolün
tamamlandığını belirtir. Kayıtlar `GET /api/notifications` ve
`PUT /api/notifications/{notification_id}/read` uçlarından kullanılır.

## Yönetici katalogları

`GET /api/admin/catalog/{kind}` halı türü (`carpets`), leke türü (`stains`)
ve ek hizmet (`extras`) listelerini verir. `q`, `is_active`, `offset`
ve `limit` filtreleri desteklenir. `POST` yeni bir kayıt ekler.
`PUT /api/admin/catalog/{kind}/{id}` adı, açıklamayı ve aktiflik durumunu
günceller. Leke türleri için `requires_description` da ayarlanabilir.
Katalog kodları geçmiş kayıtların kimliğini korur.

`POST /api/admin/locations/cities` il, `POST /api/admin/locations/cities/{id}/districts`
ilçe ekler. `PUT /api/admin/locations/cities/{id}` ve
`PUT /api/admin/locations/districts/{id}` ilgili kaydın adını değiştirir.
İl plaka kodu ve ilçenin bağlı olduğu il oluşturulurken belirlenir.
Tüm yazma işlemleri yönetici denetim kaydı oluşturur.

## Tekrar sipariş hazırlığı

`GET /api/carpets/{carpet_id}/passport` geçmişindeki `order_payments`
listesi doğrulanmış sipariş ödemelerini tutar. Tutarlar ilgili siparişin
tamamına aittir.

Teslim edilmiş siparişin sahibi `GET /api/orders/{id}/reorder` ile aynı
firmanın yeniden sipariş önerisini alır. Aktif halıların geçmiş hizmetleri
kullanılabilirliklerine göre ayrılır, arşivlenmiş halılar ayrıca listelenir.
Eski kesin teklif mevcutsa kabul edilen hizmet kalemleri kaynak alınır.
Adres ve mevcut halı durumu yeni sipariş formunda seçilir. Fiyatlar
`POST /api/orders/preview` ile güncel tarifelerden yeniden hesaplanır.

## Halı bakım ve yıkama hatırlatmaları

SQL 75, müşterinin halısı başına tek periyodik planı ve son bildirim
kimliğini saklar. API'ler halının sahibi olan aktif müşteri oturumuna açıktır.

| Yöntem ve yol | Davranış |
| --- | --- |
| `GET /api/carpets/{carpet_id}/maintenance-reminder` | Kaydı getirir. Plan kurulmadıysa `null` döner. |
| `PUT /api/carpets/{carpet_id}/maintenance-reminder` | Planı oluşturur, günceller veya yeniden etkinleştirir. |
| `DELETE /api/carpets/{carpet_id}/maintenance-reminder` | Planı duraklatır ve `204` döner. |

`PUT` gövdesinde `interval_months` tam sayı ve 1–60 aralığındadır.
İsteğe bağlı `next_reminder_at` gelecekteki ilk zamanı saat dilimiyle verir
(örneğin `2027-06-01T10:00:00+03:00`). Tarih atlanırsa yeni plan bir dönem
sonra başlar. Aynı aktif aralığı tarihsiz tekrar kaydetmek planı kaydırmaz.
Arşivlenmiş halılar için çalışma durur ve halı yeniden etkinleşene kadar
yeni bildirim oluşmaz.

Backend dizininden aşağıdaki komut zamanı gelen planları işler. Düzenli
gönderim için bu komutu sunucu zamanlayıcısından çalıştırın.

```bash
python -m app.scripts.send_carpet_maintenance_reminders --limit 50
```

Her çalıştırma zamanı gelen plan başına bir uygulama içi bildirim oluşturur
ve sonraki tarihi geleceğe taşır. Uzun bir arada kaçırılan dönemler tek
bildirimle karşılanır. Tarihler İstanbul takvimine göre hesaplanır ve kısa
aylarda ayın son günü kullanılır. Son bildirim mevcut `GET /api/notifications`
ucunda listelenir. Yinelenen çalışanlar aynı plan için ikinci kayıt oluşturmaz.

## E-posta, SMS ve push gönderimi

`backend/sql/notification_delivery.sql` yeni uygulama içi bildirimler için
etkin dış kanallara aynı işlemde gönderim kaydı açar. Kurulumda eski bildirimler
kuyruğa alınmaz. SQL 73, sağlayıcıya ait deneme geçmişi için
`notification_delivery_attempts` tablosunu kurar. Mevcut gönderim çalışanı
`notification_deliveries` kuyruğunu ve oradaki deneme sayaçlarını kullanır.
Kullanıcılar aşağıdaki API'lerle tercihlerini yönetir.

| İşlem | Yöntem ve yol |
| --- | --- |
| Kendi kanal tercihlerini listele | `GET /api/notifications/channels` |
| Kanalı aç veya kapat | `PUT /api/notifications/channels/{channel}` |
| Gönderim durumlarını incele | `GET /api/admin/notification-deliveries` |

Kanal için `{"enabled": true}` veya `{"enabled": false}` gönderilir. E-posta
ve SMS kayıtlı hesap bilgilerini kullanır. Push açılırken `device_token`
gönderilir. Tercih veya kayıtlı adres değişirse sıradaki eski işler iptal edilir.
Yönetici listesi `notification_id`, `channel`, `status`, `offset` ve `limit`
ile filtrelenebilir. Liste teslimat durumunu ve deneme sayılarını verir.

Kanalın etkin `tr-TR` şablonunda `template_key` ile `notification_type`
bildirim türüne eşitse şablon gönderim kaydına kopyalanır. Bu şablonda
`$title`, `$message` ve `$order_id` kullanılabilir. Şablon yoksa uygulama içi
bildirim metni kullanılır. SMS varsayılan metni başlığı da içerir.

### Gönderim servisini çalıştırma

`NOTIFICATION_RELAY_URL` ve `NOTIFICATION_RELAY_TOKEN` ayarları verildikten
sonra backend dizininde `python -m app.scripts.send_notifications --limit 50`
çalıştırılır. Komut zamanlayıcıdan yeniden çalıştırılabilir. Dış servise bağlantı
HTTPS ve Bearer token kullanır.

- `PUT /deliveries/{delivery_key}` ilk gönderimi kaydeder. Gövde `channel`,
  `destination`, `title`, `body` ve `template_reference` alanlarını taşır.
  Servis aynı anahtar için tek gönderim yapmalı ve mevcut durumu döndürmelidir.
- `GET /deliveries/{delivery_key}` sağlayıcıdan alınan güncel teslimat durumunu
  döndürür. Her iki isteğin başarılı yanıtı `{"status":"accepted"}`,
  `{"status":"delivered"}` veya `{"status":"failed"}` biçimindedir.
- Geçici gönderim hatalarında artan bekleme süresiyle toplam altı deneme
  yapılır. Kabul edilen işlerin sonucu 15 dakika arayla en fazla 48 kez sorgulanır.
  Çalışan kesintiye uğrarsa işlem süresi dolduğunda aynı anahtarla devam eder.

Canlı gönderim için bu sözleşmeyi uygulayan bir servis ve kanal sağlayıcılarının
test hesapları gerekir. Hesaptaki e-posta ve telefonun sahiplik doğrulaması canlı
kanallar açılmadan önce tamamlanmalıdır.

## Fotoğraf analizi, firma önerisi ve operasyon planlama

| İşlem | Yöntem ve yol |
| --- | --- |
| Siparişin analiz izin metnini ve kararını oku | `GET /api/orders/{order_id}/policies` |
| Analiz iznini ver veya geri çek | `PUT /api/orders/{order_id}/ai-consent` |
| Halı kartında siparişsiz analiz iznini oku, ver veya geri çek | `GET` veya `PUT /api/evidence/carpet/{carpet_id}/ai-consent` |
| Fotoğraf analizi iste veya geçmişini oku | `POST` veya `GET /api/evidence/photos/{photo_id}/analyses` |
| Düzgün yönlendirilmiş ölçüm fotoğrafı | `GET /api/evidence/photos/{photo_id}/analysis-image` |
| Referans ölçümünü hesapla | `POST /api/evidence/photos/{photo_id}/measurements/preview` |
| Müşteri düzeltmesini halı kartına uygula | `PUT /api/evidence/photos/{photo_id}/analyses/{analysis_id}/carpet-profile` |
| Hizmet bölgesindeki firmaları öner | `GET /api/vendors/recommendations?district_id=1` |
| Sipariş talep tahminini oku | `GET /api/admin/reports/demand-forecast?days=7` |
| Seçilen randevular için rota önizle | `POST /api/vendors/{vendor_id}/route-plan` |

Sipariş sahibi güncel izin `version` değeriyle `decision` alanına
`granted` veya `withdrawn` gönderir. Analizi sipariş sahibi veya fotoğrafa
erişebilen firma personeli isteyebilir. Başarılı analiz aynı fotoğraf ve model
sürümü için yeniden kullanılır. Başarısız sonuçlar ve model sürümleri SQL 20'deki
analiz geçmişinde tutulur. Bulgular firma kontrolünün ve teklifin dışında,
ayrı bir analiz kaydı olarak saklanır.

Varsayılan `CARPET_ANALYSIS_PROVIDER=relay` mevcut HTTPS sözleşmesini kullanır.
Analiz hizmeti `CARPET_ANALYSIS_URL`, `CARPET_ANALYSIS_TOKEN`,
`CARPET_ANALYSIS_MODEL` ve `CARPET_ANALYSIS_MODEL_VERSION` ile yapılandırılır.
HTTPS isteği Bearer token ile `photo` JPEG dosyasını ve `model_name` ile
`model_version` alanlarını gönderir. JPEG kopyası en çok 1600 piksel uzun
kenarla ve fotoğraf üstverileri kaldırılarak üretilir. Yanıt
`{"image_usable":true,"findings":[{"kind":"stain","label":"Leke izi","confidence":0.8}]}`
biçimindedir. `kind` değeri `stain` veya `damage` olabilir. İsteğe bağlı
`region` alanı, analiz edilen görsele göre 0–1 aralığında `left`, `top`,
`right` ve `bottom` sınırlarını alır.

Tür ve doku önerileri `raw_result.carpet_type` ve `raw_result.texture` ile
gelir. `label` ve varsa `confidence` taşırlar. Tür önerisinin `code` alanı
katalogdan seçim yapmak için kullanılabilir. Görsel uygunsa leke yoğunluğu
`severity` alanında `light`, `moderate` veya `heavy` olarak döner.

Ölçüm önizlemesi aynı düzlemdeki referans ve halı için `reference_corners`
ve `carpet_corners` adlı dört noktalı dizileri alır. Noktaları sol üstten
saat yönünde `{"x": 0.2, "y": 0.1}` biçiminde normalleştirin ve referansın
`reference_width_m`, `reference_length_m` değerlerini gönderin. Sunucu
perspektifi düzelterek `width_m`, `length_m` ve `sqm` tahminini verir.

Halı kartı kaydı, müşterinin gönderdiği `carpet_type_id`, `texture`, `has_stains` veya
birlikte verilen `width_m` ve `length_m` alanlarına dayanır. Güncelleme
fotoğrafın bağlı olduğu müşterinin aktif halısı ve başarılı analizle
sınırlıdır. Önceden verilen siparişin beyanı ve orijinal analiz geçmişi korunur.

### Halılarım üzerinden siparişsiz analiz

1. Halı kartı oluşturun. `GET /api/evidence/carpet/{carpet_id}/photo-consent` ile
   fotoğraf saklama metnini okuyun. Aynı uca `PUT` ile
   `{"decision":"granted","consent_version":"1"}` gönderin. Ardından
   `POST /api/evidence/carpet/{carpet_id}/photos` ucuna multipart `file` gönderin.
2. `GET /api/evidence/carpet/{carpet_id}/ai-consent` ile ayrı analiz metnini
   ve sürümünü alın. Aynı uca `PUT` ile `decision` ve dönen `consent_version`
   değerini gönderin. Yalnız halının sahibi analiz isteyebilir.
3. Fotoğraf kimliğiyle yukarıdaki analiz, geçmiş ve ölçüm uçlarını kullanın.
   Siparişsiz analiz yanıtında `carpet_id` dolu ve `order_item_id` boştur.
4. Müşteri, inceleyip onayladığı alanları `carpet-profile` ucuna gönderir.
   SQL 76, kaynak analiz kimliğiyle kart sürümü oluşturur ve güncel kartı
   yeniler. Doku güncel karttaki `texture` alanına kaydedilir. Kart daha sonra
   `GET /api/carpets/{carpet_id}` ile okunur ve siparişte kullanılabilir.

AI izni geri çekildikten sonra müşteri önceki sonuçlarını okuyabilir. Yeni
analiz, analiz önizlemesi ve AI sonucundan kart kaydetme için yeniden izin gerekir.

`CARPET_ANALYSIS_PROVIDER=openai` doğrudan OpenAI Responses API'yi kullanır.
`CARPET_ANALYSIS_TOKEN` sağlayıcı anahtarıdır. `CARPET_ANALYSIS_MODEL` görsel
girdi ve yapılandırılmış çıktı destekleyen model kimliğini, tercihen model
sürümüyle birlikte, alır. `CARPET_ANALYSIS_MODEL_VERSION` uygulamadaki sonuç
sürümünü verir. Kayıtta bu sürüme sağlayıcı ve istem sürümü eklenir.
Analiz, fotoğraf için geçerli müşteri izniyle başlatılır.
[Görsel girdi](https://developers.openai.com/api/docs/guides/images-vision?api-mode=responses)
[Yapılandırılmış çıktı](https://developers.openai.com/api/docs/guides/structured-outputs)

### Gemini ile gerçek fotoğraf analizi

Google AI Studio'dan aldığınız Gemini anahtarını sunucudaki `backend/.env`
dosyasında veya dağıtım ortamının gizli değişkenlerinde tanımlayın.

```dotenv
CARPET_ANALYSIS_PROVIDER=gemini
GEMINI_API_KEY=
CARPET_ANALYSIS_MODEL=gemini-3.5-flash-lite
CARPET_ANALYSIS_MODEL_VERSION=v1
```

Gemini, müşteri AI izni verdikten sonra üstverileri temizlenmiş JPEG kopyasını
alır. Gemini'den en fazla üç bulgu istenir. Sunucu dönen halı türü, doku,
leke ve hasar bulgularını tam JSON şemasına göre doğrular. Gemini HTTP 503
döndürürse sunucu kısa aralıklarla en fazla iki kez yeniden dener.
Analiz geçmişinde model kimliği ve `gemini-v1/`
önekli sürüm görünür. Model değiştiğinde veya değerlendirme kuralları
güncellendiğinde sürüm değerini artırarak yeni analiz alınabilir.
[Gemini görsel girdi](https://aistudio.google.com/docs/image-understanding?generate-content=true) ·
[Gemini yapılandırılmış çıktı](https://aistudio.google.com/docs/structured-output?generate-content=true)

API'yi yeniden başlattıktan sonra mevcut fotoğraf analiz ekranını kullanın.
Yerel demo API'sini kurgusal bir halı görseliyle sınamak için depo kökünde
`.venv/bin/python scripts/demo_smoke.py --gemini-photo-analysis` çalıştırın.

Paylaşımına izin verilen etiketli fotoğrafları manifestle aynı dizinde veya
onun altında tutun. `expected` alanı `["stain"]`, `["damage"]`, iki bulgu
birlikte, temiz halı için `[]` veya değerlendirilemeyen fotoğraf için `null` alır.

```json
{"samples":[{"file":"stain.jpg","expected":["stain"]},{"file":"clean.jpg","expected":[]}]}
```

Backend dizininden önce yerel kontrolü, sağlayıcı ayarları hazır olduğunda
model ölçümünü çalıştırın.

```bash
python -m app.scripts.evaluate_carpet_analysis --check-only /path/to/samples.json
python -m app.scripts.evaluate_carpet_analysis /path/to/samples.json
```

Yerel kontrol fotoğrafların biçim ve boyutunu doğrular, etiket dağılımını
gösterir ve ağ isteği yapmaz. Model ölçümü backend `.env` dosyasını okur.
Başka bir ayar dosyası için `--env-file` kullanılabilir.

Rapor örnek bazında tam eşleşme, hatalı analiz sayısı ve bulgu türüne göre
precision ve recall verir. Başarısız istekler ayrı sayılır ve bulgu
metriklerinin paydasına girmez. Fotoğraf dosya adı sağlayıcıya gönderilmez.

### Firma önerisi

İlçeyle öneri almak için `GET /api/vendors/recommendations?district_id=1`
kullanılır. Mesafeyi dahil etmek için müşteri
`POST /api/vendors/recommendations` gövdesinde kendi `address_id` değerini
gönderir. API ilçeyi bu adresten alır. Firma sahibi veya yöneticisi
`GET` ve `PUT /api/vendors/{vendor_id}/facility-location` üzerinden tesisin
`latitude` ve `longitude` değerlerini yönetir. İki değer `null` gönderilirse
konum kaldırılır. Mesafe kuş uçuşu hesaplanır. Yanıtta koordinat yerine
yaklaşık `distance_km` bulunur.

Öneriler hizmet bölgesinde aktif olan uygun firmalarla sınırlıdır.
`carpet_type_id` ile aktif m² tarifesi, halı türü seçilmediğinde asgari tutar
fiyat ölçütünü oluşturur. Arama filtreleri, alım tarih aralığı ve sayfalama
önerilerde de geçerlidir. `next_available_pickup` ilk boş alımı,
`remaining_pickup_capacity_7d` sonraki yedi gündeki boş alım yerlerinin
toplamını gösterir. İstenen, onaylanan ve tamamlanan randevular kapasiteyi
doldurur. İptal ve ret kayıtları kapasiteyi düşürmez.

Boş alım saati olan firmalar önce gelir. Grup içinde öneri puanının ağırlığı
puan %25, fiyat %20, mesafe %15, ilk alım %15, boş kapasite %15 ve hizmet
süresi %10. Puan hesabı az yorumlu firmalarda beş adet 3 yıldızlık başlangıç
ağırlığı kullanır. Diğer ölçütler filtreyle eşleşen firmalar arasında
sıralanır. Müşteri konumu yoksa kalan ağırlıklar 100'e ölçeklenir.
Tesis konumu eksikse o firmanın mesafe alanı `null` olur.

Firma yöneticisi konumu **Firma Ayarları → Tesis Konumu** bölümünden girer.
Müşteri kendi adresine enlem ve boylam ekledikten sonra **Firma Ara →
Filtreler → Mesafe için kayıtlı adres** alanında bu adresi seçebilir.

Talep tahmini İstanbul takvimine göre yarından başlayarak 1–14 gün için
verilir. Varsayılan `mode=recent` son sekiz haftada aynı haftanın gününü
kullanır. `mode=seasonal`, son 104 haftanın aynı mevsim ve hafta gününü
kullanır. Mevsimler Aralık–Şubat, Mart–Mayıs, Haziran–Ağustos ve Eylül–Kasım.
`vendor_id` firma, `district_id` de siparişte kayıtlı alım ilçesiyle filtreler.
Alım ilçesi mevcut il ve ilçe adlarına göre eşleştirilir.
Her tahmin satırı kullanılan geçmiş gün sayısını verir. Eşleşen gözlem
yoksa beklenti `null` döner.

Rota isteği 1–25 benzersiz `appointment_ids`, `origin` konumu ve saat dilimli
`starts_at` alır. Varsayılan `travel_mode=straight_line` kuş uçuşu mesafe
ve `speed_kmh` değerini kullanır. `stop_minutes` her modda geçerlidir.

| Mod | Sürüş hesabı |
| --- | --- |
| `straight_line` | Kuş uçuşu mesafe ve yerel hız varsayımı |
| `road` | `ROUTING_OSRM_URL` üzerinde yol mesafesi ve sürüş süresi |
| `traffic` | `ROUTING_GOOGLE_API_KEY` ile Google Routes trafik ağırlıklı sürüş süresi |

Yol sağlayıcıları yalnızca seçilen modda çağrılır ve sadece koordinatlar
gönderilir. `traffic_reference_at` tahminin hangi saat için alındığını verir.
Trafik matrisi bu saatte bir kez hesaplanır ve bütün etaplarda aynı tahmin
kullanılır. Sağlayıcı bir etapta başka hesaplamaya dönerse `traffic_applied`
alanı `false` olur. Planlayıcı randevu penceresine sığan en erken tamamlanabilen
durağı seçer. Konumu eksik, erişilemeyen ve zaman penceresine sığmayan duraklar
ayrı gerekçelerle listelenir. Sağlayıcı yapılandırılmadığında ilgili mod 503
döndürür. [OSRM Table](https://project-osrm.org/docs/v26.6.1/http)
[Google Routes Matrix](https://developers.google.com/maps/documentation/routes/compute_route_matrix)

`ROUTING_GOOGLE_API_KEY` test anahtarı backend `.env` dosyasına eklendikten
sonra trafik sağlayıcısını backend dizininden kontrol edin.

```bash
python -m app.scripts.check_traffic_routing
```

Komut İstanbul'daki iki örnek koordinatla dört matris elemanı ister.
İki yönde de geçerli mesafe ve süre ile `traffic_applied=true` geldiğinde
`confirmed=true` döner. Sağlayıcının alternatif hesaplamasını veya eksik
bir yönü ayrıca gösterir ve çıkış kodu 1 olur. `--env-file` ile farklı bir
yerel ayar dosyası seçilebilir.

## Firma finans kayıtları

### Demo ödeme ve iade API’leri

| İşlem | Yöntem ve yol |
| --- | --- |
| Müşteri olarak demo ödeme yap | `POST /api/orders/{order_id}/payment/demo` |
| Admin olarak iade talebi aç | `POST /api/admin/refunds` |
| Bekleyen iade talebini iptal et | `PATCH /api/admin/refunds/{refund_id}/cancel` |
| Demo iade sonucunu uygula | `POST /api/admin/refunds/{refund_id}/demo-result` |

Ödeme gövdesi `outcome` (`succeeded` veya `failed`) ve UUID biçiminde
`idempotency_key` alır. Ağ hatasında aynı anahtarı ve sonucu tekrar gönderin.
Başarısız denemeden sonra yeniden ödeme yapmak için yeni anahtar üretin.
Tutar, müşterinin kabul ettiği kesin teklif ve kampanya kaydından gelir.

İade talebi `payment_id`, `amount`, `reason` ve UUID biçiminde
`idempotency_key` alır. İlk yanıtta `201`, aynı istek tekrarlandığında
`200` döner. Talep ödeme bakiyesinden yer ayırır. Bekleyen talepler iptal
edilebilir. Demo iade sonucu `outcome` alanıyla gönderilir.

Demo sonuç uçları `DEMO_MODE=1` ile yerel `hali_yikama_demo` veritabanında
çalışır. Normal ortamda iade talebi `pending` kaydı oluşturur. Sağlayıcıyla
tahsilat ve iade, ayrı entegrasyon gerektirir.

Aktif firma sahibi veya yöneticisi kendi firmasının ödeme, iade, komisyon
ve hakediş kayıtlarını aşağıdaki uçlardan okuyabilir.

| Kayıt | API |
| --- | --- |
| Ödemeler ve filtrelenen tahsilat özeti | `GET /api/vendors/{vendor_id}/finance/payments` |
| İadeler | `GET /api/vendors/{vendor_id}/finance/refunds` |
| Doğrulanmış ödemelerin komisyonları | `GET /api/vendors/{vendor_id}/finance/commissions` |
| Hakedişler | `GET /api/vendors/{vendor_id}/finance/payouts` |

Dört uç `offset` ve `limit` alır. Ödeme ve iadelerde `q` ve `status`,
hakedişlerde `status` kullanılabilir. Ödeme özeti seçili filtrelerin
tamamını kapsar. Tahsilat toplamına yalnızca doğrulanmış ödemeler girer.
Kayıtlar salt okunurdur.

## Firma dönem raporu

`GET /api/vendors/{vendor_id}/finance/report` aktif firma sahibi ve
yöneticisine açıktır. `period` alanı `weekly`, `monthly`, `yearly` veya
`custom` alır. Özel dönemde ISO tarihli `start_date` ve `end_date` birlikte
gerekir. İki tarih de kapsanır ve aralık en fazla 366 gündür. Takvim
`Europe/Istanbul` saat dilimini kullanır.

Sipariş ve teslim adetleri, dönemde oluşturulan siparişler üzerinden
hesaplanır. İsteğe bağlı `status` bu adetleri filtreler. Brüt tahsilat ve
kaydedilmiş komisyon ödeme tarihine, tamamlanmış iadeler iade tarihine,
ödenen hakedişler ödeme tarihine göre ayrı gösterilir. Tahsilata doğrulanmış
ödemeler, hakediş toplamına doğrulanmış başarılı kayıtlar girer. Parasal
tutarlar ondalık dize olarak döner.

## Firma abonelikleri

SQL 64 üzerindeki abonelik paketlerini aktif platform yöneticisi yönetir.
Onaylı firmanın sahibi ve aktif firma yöneticisi etkin paketleri ve kendi
firmasının abonelik geçmişini görebilir. Abonelik başlatma ve iptal işlemleri
firma sahibine açıktır.

| İşlem | Yöntem ve yol |
| --- | --- |
| Paketleri listele veya yeni paket oluştur | `GET` veya `POST /api/admin/subscription-plans` |
| Paketi oku veya güncelle | `GET` veya `PUT /api/admin/subscription-plans/{plan_id}` |
| Paket etkinliğini değiştir | `PATCH /api/admin/subscription-plans/{plan_id}/status` |
| Firma aboneliklerini incele | `GET /api/admin/vendor-subscriptions` |
| Etkin paketleri listele | `GET /api/vendors/{vendor_id}/subscription-plans` |
| Abonelik geçmişini oku veya abonelik başlat | `GET` veya `POST /api/vendors/{vendor_id}/subscriptions` |
| Etkin paket ve kullanılan limitleri oku | `GET /api/vendors/{vendor_id}/subscription-usage` |
| Aboneliği iptal et | `POST /api/vendors/{vendor_id}/subscriptions/{subscription_id}/cancel` |

Başlatma isteğinde `plan_id` ve `billing_interval` (`monthly` veya `annual`)
gönderilir. Etkin ücretsiz paket için abonelik açılır. Ücretli pakette her firma
aynı paket kimliğiyle bir kez, pakette tanımlı süre kadar deneme başlatabilir.
Abonelik açıldığında paket kodu, adı ve seçilen dönem fiyatı kaydedilir.
Aynı açık abonelik yeniden istenirse API mevcut kaydı `200` ile döndürür.

İptalde `{"at_period_end": true}` dönem sonunu, `{"at_period_end": false}`
hemen iptali seçer. Yerel dönem bitince API geçmişte son durumu gösterir.

Admin ve firma panellerinde Abonelikler menüsü bu uçları kullanır. Bir paketin
personel ve aylık sipariş limitleri, aktif veya deneme aboneliğinin mevcut
döneminde uygulanır. Personel sayısı aktif üyelikleri, sipariş sayısı İstanbul
takvim ayındaki oluşturulmuş siparişleri kapsar. Limit dolunca yeni kayıt
isteği `409` döner. Boş limit veya etkin abonelik bulunmaması sınırsız kullanım
anlamına gelir. Paketteki sponsorlu görünürlük etkin dönemde firma keşfinde
gösterilir. Ücretli tahsilat ve yenileme sağlayıcı entegrasyonuna bağlıdır.
