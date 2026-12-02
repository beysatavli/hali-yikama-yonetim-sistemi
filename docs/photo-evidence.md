# Fotoğraf ve kontrol kanıtı API'si

16 Kasım 2026. Backend sorumlusu Beyza. Takip kaydı
[#39](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/39).
`feat/photo-evidence-api`, PR #38'in tesis/kontrol/teklif tabanını kullanır.
SQL 01–44 içindeki `media_files`, `carpet_photos`, `carpet_stains`,
`carpet_damages` ve `carpet_observation_photos` kayıtlarıyla çalışır.

## Kurulum ve depolama

`backend/requirements.txt` üzerinden Pillow ve python-multipart dahil
bağımlılıkları kurun. FastAPI Swagger ekranında **Evidence** grubu açılır.
Demo başlatıcısı bu bağımlılıkları da kontrol eder.

Dosyalar `MEDIA_ROOT` ortam değişkenindeki özel dizinde tutulur. Varsayılan
`backend/private_media` dizinidir ve Git dışında tutulur. Veritabanı, dosyanın
yerini ve SHA-256 özetini kaydeder. Okuma, Bearer token ile API'den yapılır.
Depo anahtarı ve sunucudaki dosya yolu yanıtta verilmez.

JPEG, PNG ve WebP kabul edilir. Dosya başına sınır 10 MiB, görsel alan sınırı
25 milyon pikseldir. Dosyanın içeriği, bildirilen MIME türü ve okunabilirliği
doğrulanır. Orijinal adın dizin kısmı temizlenir, diskte rastgele ad kullanılır.
Yükleme isteğinde token kontrolü multipart ayrıştırmasından önce yapılır.
İstek gövdesi dosya sınırına ek olarak en fazla 64 KiB form yükü içerir ve
her istekte tek dosya kabul edilir. Fotoğraf ve kanıt yanıtları
`Cache-Control: private, no-store` ile gönderilir.
`captured_at` isteğe bağlı, saat dilimli çekim zamanı beyanıdır.
`created_at` sunucunun kayıt zamanıdır.

## Uçlar

| Yöntem ve yol | Kullanım |
| --- | --- |
| `GET /api/evidence/stain-types` | Aktif leke kataloğu, kodlar ve açıklama zorunluluğu |
| `POST /api/evidence/order-item/{id}/photos` | Multipart fotoğraf yükleme |
| `GET /api/evidence/photos/{id}/content` | Yetkili dosya okuma |
| `GET /api/evidence/order-item/{id}` | Halının fotoğraf, leke, hasar ve bağlantı geçmişi |
| `POST /api/evidence/order-item/{id}/stains` | Müşteri veya tesis leke kaydı |
| `POST /api/evidence/order-item/{id}/damages` | Müşteri veya tesis hasar kaydı |
| `POST /api/evidence/photos/{id}/links` | Fotoğrafı leke veya hasara bağlama |
| `GET /api/evidence/quote/{id}` | Gönderilmiş kesin teklifin kontrol sürümlerine ait kanıtlar |

## Yetki ve aşamalar

| İşlem | Yetki ve koşul |
| --- | --- |
| Kanıt okuma | Aktif sipariş müşterisi veya ilgili firmanın aktif sahibi/yöneticisi/operasyon/kalite kontrol görevlisi |
| `phase=customer` | Sipariş müşterisi, `pending` veya `pickup_scheduled` |
| `phase=inspection` | Yetkili firma görevlisi, `under_inspection`, son `inspection_id` |
| `phase=before` | Yetkili firma görevlisi, `paid` |
| `phase=after` | Yetkili firma görevlisi, yıkama tamamlandıktan sonraki operasyon/teslimat aşamaları |
| Müşteri leke/hasarı | Sipariş müşterisi, alımdan önce |
| Tesis leke/hasarı | Son fiziksel kontrolü kaydeden yetkili kişi, `inspection_id` ile |

Fotoğraf ile gözlemin halısı, müşteri/tesis kaynağı ve kontrol sürümü eşleşir.
Her bağlantı tek bir leke veya hasar içerir. Aynı bağlantı yeniden gönderildiğinde
mevcut kayıt döner. Personel görevi kaldırıldığında eski token ile erişim yeniden
veritabanından kontrol edilir.

## İstek örnekleri

Müşteri fotoğrafı yükleme örneğinde `ITEM_ID` sipariş kaleminin kimliğidir.

```bash
curl -H "Authorization: Bearer $TOKEN" \
  -F 'phase=customer' \
  -F 'caption=Salon halısının alımdan önceki durumu' \
  -F 'file=@salon.jpg;type=image/jpeg' \
  "http://127.0.0.1:8010/api/evidence/order-item/$ITEM_ID/photos"
```

Tesis fotoğrafında `phase=inspection` ve `inspection_id` form alanları kullanılır.
Leke kaydı aşağıdaki JSON gövdesiyle ilgili halının `/stains` ucuna gönderilir.
Müşteri kaydında `inspection_id` boş bırakılır.

```json
{
  "inspection_id": 42,
  "stain_type_id": 2,
  "quantity": 2,
  "severity": "medium",
  "position_description": "Sol köşe"
}
```

Hasar kaydı `/damages` ucuna gönderilir.

```json
{
  "inspection_id": 42,
  "damage_type": "fringe_problem",
  "severity": "light",
  "description": "Saçaklarda aşınma var."
}
```

Fotoğraf bağlantısı `/photos/{photo_id}/links` ucuna `{"stain_id": 15}` veya
`{"damage_id": 9}` gövdesiyle eklenir. Gözlem düzeltmesi yeni kayıt olarak,
önceki gözlemin `supersedes_id` alanıyla yapılır. Listeleme geçmişi birlikte
döndürür, `supersedes_id` ilişkisi düzeltme zincirini gösterir.

## Teklif sürümü ve hata yolları

Kesin teklifin `sent_at` zamanı oluştuğunda kullanılan fiziksel kontrolün
fotoğraf, leke/hasar ve bağlantı kümesi API'de korunur. Teklif sonradan geri
çekilse de aynı kontrol sürümüne ekleme kapanır. Eski teklifin kanıt okuması
o teklifin kalemlerindeki `inspection_id` değerlerini esas alır.

Firma `awaiting_price_approval` veya `price_rejected` aşamasında mevcut
`POST /api/inspections/order-item/{id}` ucuyla yeni kontrol sürümü açabilir.
Bu işlem siparişi `under_inspection` aşamasına alır. Yeni teklif bu son sürüme
bağlanır. Müşteri kararı ile kontrol revizyonu sipariş kilidi altında yürür.
Kabulden sonraki aşamalarda yeni fiziksel kontrol açılması engellenir.

Aynı kullanıcı, dosya içeriği, dosya adı, aşama, kontrol, açıklama ve çekim zamanı
ile fotoğraf yüklemesini tekrarlarsa mevcut fotoğraf döner. Yanıt kaybından sonra
bu bilgiler aynı tutularak işlem sürdürülebilir. Leke/hasar kaydı yanıtı kaybolursa
halının kanıt listesinden kaydedilen gözlem kontrol edilir.

| HTTP | Durum |
| --- | --- |
| `401` | Eksik/geçersiz token |
| `403` | Aktif hesap veya işlem yetkisi eksik |
| `404` | Kullanıcının erişebildiği halı/fotoğraf/gözlem bulunamadı |
| `409` | Yanlış aşama, eski/dondurulmuş kontrol veya SQL kuralı çakışması |
| `413` | Boş ya da 10 MiB üstündeki dosya |
| `415` | Desteklenmeyen veya içeriğiyle uyuşmayan MIME türü |
| `422` | Bozuk görsel, piksel sınırı veya geçersiz istek alanı |
| `503` | Dosya/depo erişimi, bütünlük hatası veya DB bağlantı sorunu |

DB yazımı commit aşamasından önce başarısız olursa oluşturulan dosya temizlenir.
Commit yanıtı belirsizse dosya korunur, başarılı kaydın fotoğrafı kaybolmaz.
Bu durumda veya sunucu çökmesinde DB kaydıyla eşleşmeyen bir dosya kalabilir.
Temizleme öncesinde depo anahtarı DB ile karşılaştırılmalıdır. Veritabanı ve
özel fotoğraf dizini birlikte yedeklenmelidir. Eski `sha256=NULL` yerel kayıtlarda
okuma boyutu doğrulanır, yeni yüklemelerde özet de doğrulanır.

## Doğrulama ve devam eden işler

Ortak demo entegrasyonunda müşteri sipariş detayında **Halı fotoğrafları**
sayfasından alımdan önce fotoğraf ekleyebilir. Firma, **Tesis ve Teklifler**
ekranında son fiziksel kontrolü kaydettikten sonra aynı sürüme fotoğraf
yükleyebilir. Kesin teklif fotoğrafları, iki panelde de gönderilmiş teklifin
bağlı kontrol sürümünden okunur.

Müşteri alımdan önce aynı ekrandan leke ve hasar bildirip kayıtlarını kendi
fotoğrafına bağlayabilir. Firma ekranında leke ve hasar kaydını kontrolü yapan
personel oluşturur. Fotoğraf seçimi fotoğrafın kaynağına ve kontrol sürümüne
uygun kayıtları sunar. İki panelde de teklif fotoğraflarının altındaki kayıtlar
gönderilmiş teklifin kanıt yanıtından gösterilir.

16 Kasım 2026'da ayrı PostgreSQL 16 ve gerçek SQL 01–44 ile **336 passed,
1 warning**. Yeni 27 test, dosya biçimleri ve sınırlarını, yetkileri, sürüm
geçmişini, tekrarları, dosya/DB geri almasını ve üç eşzamanlılık senaryosunu kapsar.
OpenAPI'de sekiz uç doğrulandı. Uyarı mevcut Starlette/httpx bildirimidir.

Doğrudan SQL üzerinden kanıt bütünlüğü #16'da takip edilir.
Bu sürüm `local-private` dosya deposunu kullanır. Harici depolama sağlayıcıları
için ayrıca uyarlama gerekir. Sonraki backend paketi ödeme başlatma, doğrulanmış
ödeme sonucu, tekrar bildirim, başarısızlık/yeniden deneme ve iade akışıdır.
