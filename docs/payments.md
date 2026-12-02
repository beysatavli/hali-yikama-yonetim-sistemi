# Ödeme altyapısı

Backend, SQL 28–29 içindeki `payments` ve `payment_events` tablolarını kullanır.
Müşterinin kabul ettiği kesin teklifin kayıtlı tutarı ve para birimi ödeme
denemesine aktarılır. Sıfır tutarlı teklifler tahsilat başlatmaz.

## Müşterinin ödeme durumu

`GET /api/orders/{order_id}/payment` yalnızca sipariş sahibine tutarı,
para birimini, deneme durumunu ve varsa tahsilat zamanını döndürür. Tutar
ondalık dize olarak serileştirilir. Sipariş başka bir müşteriye aitse veya
ödeme kaydı yoksa aynı 404 yanıtı döner. Yanıt önbelleğe alınmaz.

```json
{"amount":"447.30","currency":"TRY","status":"processing","paid_at":null}
```

## Sağlayıcı bağlantısı

Sağlayıcı ve test hesabı seçildiğinde sunucudaki adaptör şu işlemleri ayrı
veritabanı oturumlarında çağırır. Bu aşamada müşteriye açık tahsilat başlatma
veya sağlayıcı bildirim ucu kapalıdır.

1. `PaymentService.begin` sipariş sahibini ve kabul edilmiş teklifi doğrular.
   Aynı sipariş için bekleyen veya işlenen denemeyi döndürür. Adaptör sunucu
   ayarındaki sağlayıcıyı ve kayıttaki tutarı kullanır. Sağlayıcı çağrısında
   kayıtlı UUID idempotency anahtarı olarak kullanılır. Açık denemede anahtarın
   geçerliliği dolmuşsa yeni tahsilattan önce sağlayıcıda mutabakat yapılır.
2. `bind_provider_payment` sağlayıcının kimliği doğrulanmış yanıtındaki ödeme
   kimliğini denemeye bağlar. Sağlayıcıya ağ çağrısı veritabanı işleminin
   dışında kalır. Zaman aşımında mevcut anahtarla sağlayıcı sonucu sorgulanır.
3. Adaptör, sağlayıcının resmi doğrulama yöntemini kullanır ve doğru hesap ile
   test/canlı ortamı doğrular. Sonuç yalnızca bu doğrulamadan sonra
   `VerifiedPaymentResult` olarak `apply_verified_result` metoduna verilir.
   Bildirim referans, tutar ve para birimiyle eşleşir. Başarı için paranın
   tahsil edilmiş olması ve sağlayıcının tahsilat zamanını vermesi gerekir.
   Ödeme referansı bağlanmadan gelen sonuç, bağlantıdan sonra yeniden işlenir.

Başarı, siparişin `paid` durumu ve işlenen bildirim aynı veritabanı işleminde
kaydedilir. Aynı sağlayıcı bildirim kimliğinin tekrarı ek değişiklik yapmaz.
Çelişkili bildirim işlem dışı kalır ve sağlayıcı ile mutabakat gerektirir.
Bildirim kaydına yalnızca tutar, para birimi ve varsa tahsilat zamanı yazılır.

Yeni deneme, önceki denemenin sağlayıcıda kesin olarak başarısız veya iptal
olduğu ve sonradan tahsil edilemeyeceği doğrulandıktan sonra açılır. Ağ hatası
veya belirsiz sonuç, önceki denemeyi açık bırakır. Sağlayıcı test hesabıyla
uçtan uca doğrulama ve iade işlemleri teslim planında açıktır.

Bildirim doğrulaması ve yeniden deneme davranışına örnekler.
[Stripe bildirim doğrulaması](https://docs.stripe.com/webhooks#verify-events-are-sent-from-stripe) ·
[Stripe idempotent istekler](https://docs.stripe.com/api/idempotent_requests)
