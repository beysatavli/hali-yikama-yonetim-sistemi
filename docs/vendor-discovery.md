# Firma keşfi ve hizmet bölgesi API'leri

Bu paket `feat/vendor-discovery-service-areas` dalındadır. Tabanı
`feat/carpet-tracking-passport` dalıdır; önceki paketler sırayla birleştirilmelidir.
Gamze'nin `gamze/60839d3` SQL 01–44 sözleşmesini kullanır. SQL dosyaları,
tablo/kolon adları ve mevcut firma listesi yanıt biçimi değiştirilmedi.

## SQL eşleştirmesi

| SQL kaynağı | ORM / kullanım |
| --- | --- |
| `04_cities_districts.sql` / `cities` | `City`: `id`, `plate_code`, `name` |
| `04_cities_districts.sql` / `districts` | `District`: `id`, `city_id`, `name` |
| `06_vendor_service_areas.sql` / `vendor_service_areas` | `VendorServiceArea`: `id`, `vendor_id`, `district_id`, `pickup_fee`, `delivery_fee`, `return_fee`, `is_active`, `created_at`, `updated_at` |
| `03_vendors.sql` / `vendors` | Onay, hesap durumu, asgari sipariş tutarı ve tahmini hizmet süresi |
| `10_vendor_carpet_prices.sql` / `vendor_carpet_prices` | Seçilen halı türünün aktif m² tarifesi |
| SQL 34 / `vendor_time_slots` | Aktif, gelecekte başlayan alım saatleri |
| SQL 35 / `appointments` | Saat kapasitesini tüketen `requested`, `confirmed`, `completed` randevuları |

Yeni kalıcı veri ihtiyacında önce Gamze'nin SQL sözleşmesi hazırlanır. Bu paket
için yeni migration gerekmez. ORM modelleri mevcut PostgreSQL şemasına bağlanır;
SQL dosyalarının yerine `create_all()` ile üretim kurulumu yapılmaz.

## İl ve ilçe kataloğu

- `GET /api/locations/cities?q=İstanbul&offset=0&limit=100`
- `GET /api/locations/cities/{city_id}/districts?offset=0&limit=100`

Kimlik doğrulama gerektirmez. Liste döner; `limit` en fazla 200'dür. İl listesi
`id`, `plate_code`, `name`; ilçe listesi `id`, `city_id`, `name` alanlarını içerir.
İl bulunamazsa 404 döner. Ad/id sırası sabittir. `q` şehir adında düz metin arar;
`%` ve `_` joker olarak çalışmaz. Harf karşılaştırması veritabanının kurallarını izler.

SQL 04 yalnızca tabloları oluşturur; Türkiye il/ilçe verilerini doldurmaz.
Katalog boşsa API boş liste verir. Tam katalog ekipçe Gamze'nin veri kaynağıyla
doldurulmalıdır. Ayrı yerel demo kurulumundaki seed yalnızca İstanbul/Kadıköy
ve demo firmasının bu ilçeye hizmetini ekler; mevcut isim, ücret ve aktiflik
ayarlarını değiştirmez. Canlı veritabanına otomatik katalog yazılmaz.

## Firma hizmet bölgelerini yönetme

Bu uçlar `Authorization: Bearer <token>` ister. Aktif firma sahibi/yöneticisi
yazar; operasyon personeli ayrıca özel listeyi okuyabilir. Yetki her istekte
veritabanındaki aktif üyelikten kontrol edilir; token içindeki rol yeterli değildir.

- `GET /api/vendor-service-areas/vendor/{vendor_id}?offset=0&limit=100`
  aktif ve pasif bölgeleri listeler; en fazla 200 kayıt.
- `PUT /api/vendor-service-areas/vendor/{vendor_id}/district/{district_id}`
  aynı firma/ilçe kaydını oluşturur veya tamamen günceller; 200 döner.
- `PATCH /api/vendor-service-areas/{area_id}` yalnızca gönderilen alanları günceller.

PUT gövdesi:

```json
{
  "pickup_fee": "25.00",
  "delivery_fee": "30.00",
  "return_fee": "40.00",
  "is_active": true
}
```

PUT'ta gönderilmeyen ücretler sıfır, `is_active` true kabul edilir. Kısmi değişiklik
için PATCH kullanın. Örneğin `{"is_active": false}` kaydı silmeden hizmeti durdurur.
PATCH boş olamaz ve açık `null` değerleri kabul etmez. `vendor_id`, `district_id`
gibi alanlar gövdeden değiştirilemez. Ücretler TL'dir; sıfır veya pozitif, sonlu,
en fazla iki ondalık basamak ve `9999999999.99` olmalıdır. Aktiflik gerçek JSON
boolean olmalıdır. Yanıtta tutarlar mevcut API'yle uyumlu JSON sayısıdır.

Eşzamanlı PUT istekleri firma kilidiyle sıralanır; aynı firma/ilçede mükerrer kayıt
oluşmaz. Yetkisizlik 403, bulunamayan firma/ilçe/bölge 404, geçersiz gövde 422,
kayıt çakışması 409 döner. Silme ucu yoktur; geçmiş bağlantılar korunur.

Müşteriye açık liste:

`GET /api/vendors/{vendor_id}/service-areas?offset=0&limit=100`

Bu uç yalnızca sahibi aktif olan onaylı, silinmemiş firmaların aktif ve geçerli
ücretli bölgelerini döndürür. Uygun firma bulunamazsa 404'tür. Her bölge yanıtında
SQL alanlarına ek olarak `city_id`, `city_name`, `district_name` bulunur.

## Firma arama ve karşılaştırma

`GET /api/vendors/search` herkese açıktır. Mevcut `GET /api/vendors/` liste
sözleşmesi korunur. Yeni arama yanıtı:

```json
{
  "items": [],
  "offset": 0,
  "limit": 20,
  "has_more": false
}
```

Her firma mevcut firma alanlarına ek olarak `price_per_sqm`,
`next_available_pickup` ve `service_areas` döndürür. Bölge listesi varsa gönderilen
il/ilçe filtresiyle sınırlıdır. Sonuçlarda en az bir aktif ve geçerli ücretli
hizmet bölgesi olan, sahibi aktif, onaylı ve silinmemiş firmalar bulunur.
Bir ilde birden çok bölgesi olan firma sayfada bir kez görünür.

| Parametre | Davranış |
| --- | --- |
| `q` | Firma adında düz metin; baş/son boşluklar atılır, boş arama yok sayılır |
| `city_id`, `district_id` | Pozitif katalog kimlikleri; birlikte gönderilirse ikisi de eşleşmelidir |
| `carpet_type_id` | Aktif halı türünde aktif, geçerli tarife gerektirir |
| `max_price_per_sqm` | Seçilen tür için üst m² fiyatı; `carpet_type_id` gereklidir |
| `max_minimum_order_amount` | Firmanın asgari sipariş tutarı için üst sınır |
| `max_service_days` | Pozitif gün sınırı; süresi belirtilmemiş firma eşleşmez |
| `available_pickup=true` | En az bir müsait alım saati gerektirir |
| `pickup_from`, `pickup_until` | Saat dilimli ISO 8601; birlikte ve başlangıç < bitiş olmalıdır; müsaitlik filtresini de açar |
| `sort_by` | `company_name`, `minimum_order_amount`, `estimated_service_days`, `price_per_sqm`, `next_available_pickup` |
| `sort_order` | `asc` (varsayılan) veya `desc` |
| `offset`, `limit` | Varsayılan 0/20; en fazla 100 kayıt |

Varsayılan sıralama firma adıdır. Eşitlik firma kimliğiyle çözülür; belirtilmemiş
süre/saat her iki yönde de sonda kalır. Fiyat sıralaması halı türü gerektirir.
Halı türü seçilmezse `price_per_sqm` null'dır. Zaman aralığı verildiğinde alım
saatinin tamamı istenen aralıkta kalmalıdır; yalnızca kesişmesi yeterli değildir.
`next_available_pickup`, bu filtrelere uyan en erken başlangıçtır; yoksa null'dır.
Müsaitlik anlık bilgidir; randevu rezervasyonu mevcut randevu API'sinde yapılır.

Örnek (kimlikleri katalogdan alın):

```text
/api/vendors/search?district_id=12&carpet_type_id=3&max_price_per_sqm=150&max_service_days=4&available_pickup=true&sort_by=price_per_sqm
```

Eski SQL kayıtlarında `NaN` tutar varsa kamuya açık arama/liste bunları gizler.
Yetkili bölge listesi geçersiz ücret için 409 döner; PUT ile bütün ücretler
düzeltilebilir. Bu koruma SQL sayısal bütünlük takip işinin yerine geçmez.

Bu yönetim paketi ücretleri gösterir. Ücretlerin yeni sipariş akışında hesaplanıp
ön fiyatla birlikte kaydedilmesi sonraki [ön fiyat API'sinde](order-estimates.md)
uygulanır. Puan/yorum, öneri algoritması, müşteri karşılaştırma ekranı ve firma
bölge yönetimi ekranı bu API paketinin dışında kalan entegrasyon işleridir.

## Doğrulama

16 Kasım doğrulamasında yeni paketin 36 testi ve toplam 392 backend testi geçti.
Mevcut Starlette/httpx kullanım uyarısı dışında hata görülmedi.

`tests/test_vendor_discovery_postgresql.py`, Gamze'nin SQL 01–44 dosyalarıyla
benzersiz, geçici bir PostgreSQL veritabanında çalışır. Üç yeni modelin kolon
adları, tipleri ve null kuralları gerçek SQL ile karşılaştırılır. Yetki iptali,
eşzamanlı kayıt, ücret doğrulama, ilçe izolasyonu, filtre/sıralama/sayfalama,
randevu kapasitesi ve tekrar demo seed davranışı sınanır.

```sh
cd backend
TEST_POSTGRES_ADMIN_URL=postgresql://test_user@127.0.0.1:55472/postgres ../.venv/bin/python -m pytest -q --tb=short
```

Yalnızca ayrı test PostgreSQL'i kullanılmalıdır. Fixture oluşturduğu rastgele
isimli veritabanlarını test bitiminde kaldırır; uygulama/demo verilerini kullanmaz.
