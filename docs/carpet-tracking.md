# Halı QR, takip ve hizmet geçmişi

Bu backend paketi Gamze'nin `60839d3` commit'indeki SQL 01–44 üzerine kurulur.
API, mevcut sipariş halısı kimliğini ve kayıt geçmişini kullanır.
Takip kaydı [#41](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/41).

## SQL sözleşmesi

Backend geliştirme sırası Gamze'nin SQL tablosu ve alanları, ardından ORM/API
uyarlamasıdır. Yeni veri gereksiniminde önce SQL sözleşmesi netleştirilir.
Bu paketin alan eşleştirmeleri aşağıdadır.

| Mevcut SQL kaynağı | API'deki kullanım |
| --- | --- |
| `13_carpets.sql`, `carpets.id/customer_id/is_active` | Kalıcı halı kartı, müşteri sahipliği ve arşiv durumu |
| `14_orders.sql`, `orders.id/vendor_id/status/created_at` | Sipariş ve firma bağlamı, geçmiş sırası |
| `15_order_items.sql`, `order_items.tracking_code` | Siparişteki fiziksel halının QR kimliği |
| `15_order_items.sql`, `declared_*` | Sipariş anındaki halı adı, türü, rengi ve ölçü kopyası |
| `17_carpet_inspections.sql` | Gerçek ölçü/kondisyon ve kontrol sürümleri |
| `18/19/21/22/23` | Fotoğraf, leke, hasar ve kanıt bağlantıları |
| `25/26/27` | Gönderilmiş teklif sürümleri, fiyat kalemleri ve müşteri kararları |
| `35_appointments.sql` | Alım/teslimat/geri teslimat randevu geçmişi |
| `37_transport_tasks.sql`, `43_transport_task_status_history.sql` | Taşıma görevleri ve kaydedilmiş durum geçişleri |

`qr_payload`, `qr_url`, `history` ve `has_more` API'nin hesapladığı yanıt
alanlarıdır. ORM, yukarıdaki SQL tablo ve sütun adlarını kullanır.

## Uçlar

| Yöntem ve yol | Sonuç |
| --- | --- |
| `GET /api/order-items/{item_id}/tracking` | Sipariş halısının kimliği, beyanı ve güncel sipariş durumu |
| `GET /api/order-items/by-code/{tracking_code}` | Okutulan UUID ile aynı kaydı bulma |
| `GET /api/order-items/{item_id}/qr` | Yazdırılabilir PNG QR görseli |
| `GET /api/carpets/{carpet_id}/passport?offset=0&limit=20` | Müşterinin kendi halısına ait hizmet geçmişi |
| `PATCH /api/carpets/{carpet_id}/active` | `is_active` ile arşivleme veya yeniden etkinleştirme |

QR içeriği `hali-yikama:order-item:<tracking_code>` biçimindedir. Kimlik,
SQL 15'in tanımladığı sipariş halısına aittir. Aynı kalıcı halı başka siparişte
yeni bir `order_items` kaydı ve takip koduyla yer alır. Okutma sonrasında
istemci UUID kısmını `by-code` ucuna Bearer token ile gönderir.

QR/takip okuması aktif sipariş müşterisine ve o firmanın yetkili
sahibi/yöneticisi/operasyon/kalite kontrol görevlisine açıktır. Aktif kurye
kendisine atanmış, iptal edilmemiş bir görevin siparişindeki halıları okuyabilir.
Görev ve firma ilişkisi veritabanından kontrol edilir. QR görseli özel önbellek
başlıklarıyla döner ve kişisel adres/telefon bilgisi taşımaz.

## Pasaport yanıtı

Pasaport, aktif müşterinin sahip olduğu halı için okunur. Mevcut halı kartı
`carpet` alanında, sipariş anındaki ayrı kopyalar `history` içinde döner.
Halı kartını düzenlemek önceki siparişin `declared_*` bilgisini değiştirmez.

Her geçmiş kaydı aşağıdaki mevcut kayıtları bir araya getirir.

- Sipariş kimliği, firma adı, durum ve sipariş halısının beyanı.
- Fiziksel kontrol sürümleri ve gerçek ölçüler.
- Gönderilmiş tekliflerin o halıya ait kalemleri ve müşteri kararı.
- Fotoğraf, leke/hasar ve fotoğraf bağlantıları.
- Randevular, taşıma görevleri ve SQL 43'te kaydedilmiş durum geçmişi.

Teklifte `order_total_amount` siparişin tam teklif tutarıdır.
`carpet_total_amount` yalnızca bu halıya bağlı kalemlerin toplamıdır.
Siparişe ait sabit ücretler sipariş toplamına dahildir. Kesin teklifin
`evidence_url` değeri teklifin kullandığı kontrol sürümüne ait kanıtı açar.
`decision.total_amount` müşteri kararının sipariş tutarıdır.

Geçmiş yeni siparişten eskiye sıralanır. `offset`, `limit` ve `has_more`
sayfalamayı sağlar. `limit` 1–100 arasında olabilir. Örnek yanıt yapısı şöyledir.

```json
{
  "carpet": {"id": 7, "name": "Salon", "is_active": true},
  "history": [
    {
      "order_item_id": 12,
      "order_id": 4,
      "declared_name": "Eski siparişteki ad",
      "status": "picked_up",
      "inspections": [],
      "quotes": [],
      "photos": [],
      "stains": [],
      "damages": [],
      "photo_links": [],
      "appointments": [],
      "transport_tasks": []
    }
  ],
  "offset": 0,
  "limit": 20,
  "has_more": false
}
```

## Arşivleme

`PATCH /api/carpets/7/active` ucuna `{"is_active": false}` gönderilir.
`true` aynı kartı yeniden etkinleştirir. İşlemi aktif müşteri kendi halısı için yapar.
Müşteri halı listesi varsayılan olarak aktif kartları döndürür.
Arşivdekiler `GET /api/carpets/customer/{id}?include_inactive=true` ile alınır.
Arşivlenmiş kartın detayı, geçmiş siparişleri ve pasaportu sahibi tarafından okunabilir.

Arşivdeki halıyla yeni sipariş oluşturulması reddedilir. Arşivleme ve sipariş
oluşturma aynı halı satırlarını kilitler. Önce başlayan sipariş tamamlandıktan
sonra arşiv uygulanabilir veya önce arşivlenen halı yeni siparişte reddedilir.
Birden fazla halı aynı sırayla kilitlenir.

## Doğrulama ve sonraki bağımlılıklar

16 Kasım 2026'da Gamze'nin gerçek SQL 01–44'üyle ayrı PostgreSQL üzerinde
**356 passed, 1 warning**. Yeni 20 test, QR/takip yetkilerini, pasaportta geçmiş
ölçü ve fiyatların korunmasını, sayfalamayı, arşiv/sipariş yarışını ve 10 mevcut
ORM tablosunun SQL sütun adları/tiplerini kapsar. Uyarı mevcut Starlette/httpx
bildirimidir. Beş yeni uç OpenAPI'de doğrulandı.

QR PNG gerçek API ucundan alınıp macOS Apple Vision barkod okuyucusuyla çözüldü.
Okunan içerik API'nin sipariş halısı kimliğiyle birebir eşleşti.

Ödeme entegrasyonu ekip görüşmesini bekliyor. Pasaporttaki ödeme/iade geçmişi
ödeme paketiyle bağlanacak. Mobil/firma ekranları bu uçları kullanacak.
Geri teslim doğrulamasının kalıcı kaydı, halı bazlı operasyon/kalite geçmişi,
bakım hatırlatmaları ve diğer yeni kayıt ihtiyaçları önce Gamze'nin SQL
sözleşmesiyle tanımlanacak. Geri teslim müşteri onayının backend tamamlaması
bu şema hazır olduğunda uygulanacak.
