# Sipariş ön fiyatı ve atomik kayıt

Bu paket `feat/order-price-estimates` dalında, firma keşfi PR #44'ün üzerine
kurulur. Gamze'nin `60839d3` SQL 01–44 sözleşmesini kullanır. SQL dosyaları
değiştirilmez; yeni tablo veya kolon eklenmez.
Takip: [Issue #45](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/45).

Kullanıcının kararı: **asgari sipariş tutarı farkı otomatik eklenmez.**
Firma tutarı bilgi olarak gösterilir. Ekip hesaplama kuralını belirleyene kadar
`minimum_adjustment` kalemi üretilmez ve asgari tutarın altında sipariş engellenmez.

## Akış

1. Müşteri `POST /api/orders/preview` ile adres, halı ve isteğe bağlı ek hizmet/
   leke beyanlarını gönderir. Sunucu güncel tarifelerle hesaplar; veritabanına
   sipariş, teklif veya leke kaydı yazmaz.
2. İstemci ön fiyatı, uyarıları ve koşullu geri teslim ücretini gösterir.
3. Müşteri devam ettiğinde aynı gövdeye önizlemedeki `preview_token` eklenerek
   `POST /api/orders/with-estimate` çağrılır.
4. Sunucu aynı doğrulamaları ve hesabı tekrar yapar. Fiyat, ücret dağılımı,
   halı kartı veya istek bilgileri değişmişse 409 döner; sipariş oluşturulmaz.
   Yeni önizleme alınarak müşteriye yeniden gösterilmelidir.
5. Uygunsa sipariş, adres/halı kopyaları, ek hizmet talepleri, müşteri leke
   beyanları ve gönderilmiş ön fiyat tek transaction'da kaydedilir. 201 döner.

İki uç da Bearer token, aktif hesap ve veritabanında `customer` rolü ister.
Başka müşterinin veya arşivlenmiş halısı kullanılamaz. Firma onaylı, silinmemiş
ve sahibi aktif olmalıdır. Yanıtlar `private, no-store` başlığı taşır.

Ön fiyat karar veya ödeme değildir. Sipariş `pending` kalır. Kalıcı teklifin
türü `estimate`, durumu `sent`, ilk sürümü 1 olur; `created_by` isteği yapan
müşteridir. Bu sunucunun otomatik hesapladığı ön fiyattır; firmanın kesin teklifi
değildir. Mevcut kesin teklif/karar ve ödeme ön koşulları korunur.

## İstek

Kimlikleri gerçek katalog/halı kayıtlarından alın. Aşağıdaki örnek sade bir
önizleme isteğidir:

```json
{
  "vendor_id": 1,
  "pickup_district_id": 12,
  "delivery_district_id": 12,
  "pickup_address": {
    "recipient_name": "Örnek Müşteri",
    "recipient_phone": "5550000000",
    "city_name": "İstanbul",
    "district_name": "Kadıköy",
    "neighborhood": "Moda",
    "address_line": "Örnek Sokak No 1"
  },
  "delivery_address": {
    "recipient_name": "Örnek Müşteri",
    "recipient_phone": "5550000000",
    "city_name": "İstanbul",
    "district_name": "Kadıköy",
    "neighborhood": "Moda",
    "address_line": "Örnek Sokak No 1"
  },
  "items": [{"carpet_id": 7}]
}
```

İlçe kimlikleri firma keşfindeki katalogla aynıdır. Her iki ilçe için firmanın
aktif, geçerli ücretli bölgesi bulunmalıdır. Adresin il/ilçe adları seçilen
katalog kaydıyla Türkçe büyük/küçük harf ve baş/son boşlukları dışında eşleşir.
SQL 16'da katalogdaki adların metin kopyaları saklanır; yeni ilçe kimliği kolonu
eklenmez. Tam coğrafi veri ön koşulu [firma keşfi rehberinde](vendor-discovery.md).

Halı türü ve ölçüler varsayılan olarak müşterinin kartından alınır. Mevcut
`declared_*` alanlarıyla sipariş beyanı ayrıca verilebilir. Aktif tür, bu firmaya
ait aktif m² tarifesi ve pozitif/sonlu iki ölçü gereklidir. En fazla 50 farklı
halı seçilir; aynı halı iki kez eklenemez.

Bir halı için isteğe bağlı ek alanlar:

```json
{
  "carpet_id": 7,
  "extra_services": [
    {"extra_service_id": 3, "customer_note": "Antibakteriyel işlem istiyorum."}
  ],
  "stains": [
    {"stain_type_id": 2, "quantity": 2, "severity": "medium", "position_description": "Sol köşe"}
  ]
}
```

Her halıda en fazla 20 farklı ek hizmet ve 20 leke kaydı bulunabilir. Ek hizmet
kimliği platform kataloğuna aittir; tarife kimliği değildir. Aynı hizmet bir
halıda tekrarlanamaz. Leke türleri aktif olmalıdır; `other` için manuel ad,
açıklama gerektiren türlerde ad/açıklama zorunludur. Yeni siparişin leke kaydı
önceki kaydı düzeltemez (`supersedes_id` yalnızca null olabilir). Bildirilen
lekeler `declared_has_stains=true` yapar; açık `false` ile çelişki reddedilir.

## Hesap

| Kalem | Hesap |
| --- | --- |
| Yıkama | Her halının beyan m²'si × SQL 10 aktif m² tarifesi |
| `per_sqm` ek hizmet | İlgili halının m²'si × SQL 12 birim fiyatı |
| `per_carpet` ek hizmet | İlgili halı için bir kez |
| `fixed` ek hizmet | Hizmetin istendiği ilgili halı için bir kez |
| `per_stain` ek hizmet | İlgili halıda bu istekte bildirilen leke adetleri toplamı × birim fiyat |
| Alım | Alım ilçesinin `pickup_fee` değeri, siparişte bir kez |
| Teslimat | Teslim ilçesinin `delivery_fee` değeri, siparişte bir kez |

Miktar ve fiyat istemciden alınmaz. `per_stain` ek hizmet için leke beyanı
gereklidir. Leke bildirmenin kendisi otomatik ücret oluşturmaz; SQL 11'deki
leke türü tarifeleri bu hesapta ayrıca eklenmez. Böylece bildirilen lekeye,
seçilen ek hizmetin yanında ikinci bir otomatik işlem bedeli yazılmaz.
Leke türüne özel işlemin kesin fiyatlandırması tesis kontrolünde belirlenir.
Bu paket bütün kesin teklif mükerrer ücret kurallarını tamamlamaz (#16).

Her kalem Decimal ile iki ondalığa `ROUND_HALF_UP` yuvarlanır, toplam kalemlerin
toplamıdır. PostgreSQL'in `quote_items.line_total` hesabıyla doğrulanmıştır.
Geçersiz/pasif/eksik tarife sıfır kabul edilmez; işlem reddedilir. Çok büyük
ölçü veya toplamlar mevcut SQL sayısal alanlarının sınırında reddedilir.

Teslim ilçesinin `return_fee` değeri `conditional_return_fee` olarak gösterilir;
toplama ve ücret kalemlerine dahil edilmez. Koşullu tutar kalıcı ön fiyatın
notunda da korunur. Geri teslim gerçekleştiğinde otomatik tahsilat başlatılmaz.

## Yanıt ve tekrar çağrı

Önizlemede `quote_type`, `currency`, `total_amount`, `items`, `warnings`,
`minimum_order_amount`, `minimum_adjustment_applied=false`,
`conditional_return_fee`, `return_fee_included=false` ve `preview_token` bulunur.
Yeni önizleme yanıtındaki tutarlar iki ondalıklı metindir; miktarlar altı,
ölçüler üç ondalıklı metindir. `item_index`, isteğin `items` sırasındaki sıfır
tabanlı halı indeksidir; alım/teslim kalemlerinde null'dır.

Uyarılar kesin fiyatın fiziksel kontrolde belirleneceğini, varsa bekleyen leke
değerlendirmesini ve firmanın asgari tutarının altında kalan hesabı belirtir.
Asgari tutar uyarısı ek ücret veya engel oluşturmaz.

Kayıt yanıtı `{"order": ..., "estimate": ..., "pricing": ...}` biçimindedir.
Mevcut sipariş/teklif sayısal yanıtları korunur. Sipariş kalemlerindeki yeni
`requested_extra_services` listesi talep kimliği, `extra_service_id` ve müşteri
notunu içerir. Firma da mevcut sipariş listesinde bu talepleri okuyabilir.
Kaydedilen ön fiyat mevcut `GET /api/quotes/order/{order_id}` ile tekrar okunur.

`preview_token`, müşteri/istek, çözümlenen halı beyanı ve fiyat dökümünün değişim
kontrolüdür. Yalnızca toplamın aynı kalması yeterli değildir. Rezervasyon,
ödeme yetkisi veya idempotency anahtarı değildir. Başarılı kayıt sonrası aynı
oluşturma isteğini tekrar göndermek yeni sipariş açar. Yanıt kaybında önce
müşterinin sipariş listesini kontrol edin; otomatik oluşturma tekrarı yapmayın.

| HTTP | Anlam |
| --- | --- |
| 401 / 403 | Oturum veya aktif müşteri yetkisi yok |
| 404 | Firma kullanılabilir değil |
| 409 | Önizleme değişti, tarife/bölge geçersiz veya kayıt çakışıyor |
| 422 | Geçersiz adres/halı/ölçü/leke/ek hizmet isteği veya istemciden gönderilen fiyat alanı |
| 503 | Veritabanına erişilemiyor |

Eski `POST /api/orders/` sözleşmesi kullanılabilir; otomatik fiyat ve bu yeni
ek hizmet/leke gövdeleri için yeni iki aşamalı akış kullanılmalıdır. Mobil
sipariş formu henüz bu uçlara bağlanmadı. Kalıcı ön fiyat alanları sonraki halı
kartı ve tarife değişikliklerinden etkilenmez.

## Gamze SQL sözleşmesi ve doğrulama

| Mevcut kaynak | Kullanım |
| --- | --- |
| SQL 04 / 06 | İlçe, firma hizmet alanı ve üç taşıma ücreti |
| SQL 09 / 10 / 12 / 13 | Aktif hizmet/tür kataloğu, tarifeler ve müşterinin halı kartı |
| SQL 14 / 15 / 16 | Sipariş, beyan edilen halı ve adres kopyaları |
| SQL 08 / 21 | Müşteri leke türü/adet/açıklama beyanı |
| SQL 24 / `order_item_extra_services` | Yeni ORM: `id`, `order_item_id`, `extra_service_id`, `customer_note`, `created_at`, `updated_at` |
| SQL 25 / 26 | `estimate` ön fiyat, sürüm, değişmez kalem/ölçü/fiyat kopyaları ve hesaplanan toplamlar |

Tek commit sipariş, talepler, lekeler ve ön fiyatı birlikte kaydeder. Halı
arşivleme ile oluşturma aynı sıralı halı kilitlerini kullanır. Kayıt başarısızsa
bütün eklemeler geri alınır. Önizleme hiçbir kalıcı kayıt eklemez.

`tests/test_order_estimates_postgresql.py` gerçek SQL 01–44 ile geçici
PostgreSQL veritabanında çalışır. Yeni modelin bütün kolon adları/tipleri/null
kuralları SQL 24 ile karşılaştırılır. Ücretler, dört ek hizmet birimi, küsurat,
çoklu halı, yetki, değişen önizleme, tarihsel fiyat ve hata anında geri alma
kontrollerini içerir. Tam test komutu [firma keşfi rehberindeki](vendor-discovery.md)
ayrı PostgreSQL koşusuyla aynıdır.

16 Kasım 2026 doğrulaması: yeni pakette **36 test**, tam backend paketinde
**428 test geçti**. Ön fiyatın daha sonra kabul edilen kesin teklif yanında
değişmeden kaldığı da API'den doğrulandı. Mevcut Starlette/httpx deprecation
uyarısı dışında hata yok.
