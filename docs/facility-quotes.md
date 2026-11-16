# Tesis kontrolü ve kesin teklif

15 Kasım 2026. Çalışma dalı `feat/facility-inspection-quotes`, taban `demo/0.1`.
SQL 01–44 kullanılır; yeni şema veya veri sıfırlama gerekmez.

## Firma ekranı

`python3 scripts/demo.py start` ile demo açıldıktan sonra firma hesabıyla
giriş yapın ve **Tesis ve Teklifler** menüsüne gidin.

1. Alımı tamamlanan siparişi seçip **Tesise kabul et** düğmesine basın.
2. **Fiziksel kontrolü başlat** ile kontrol aşamasına geçin.
3. Her halının gerçek türünü, uzunluğunu/genişliğini, leke durumunu,
   kondisyon/hasarını ve kontrol notunu kaydedin. Müşteri beyanı ayrıca görünür.
   Düzeltmeler yeni kontrol sürümü oluşturur; eski kayıtlar korunur.
4. Firma sahibi/yöneticisi kesin teklif taslağı oluşturur. Yıkama, leke işlemi,
   firmanın aktif ek hizmetleri ve sabit ücretler ayrı kalemler halinde eklenir.
   Yıkama miktarı son fiziksel kontrolün m² değerinden gelir. Birim fiyatı
   hazırlayan kişi girer; otomatik tarife hesaplama bu ekrana eklenmedi.
5. Kaydedilen taslak ve kalemler yeniden açılabilir. Hatalı taslak kalemini
   kaldırıp tekrar ekleyin. Gönderilmiş teklifin kalemleri değiştirilemez.
6. Bütün halıların son kontrollerine bağlı yıkama kalemleri tamamlanınca,
   isteğe bağlı geçerlilik zamanı belirleyip teklifi gönderin.
7. Revizyon için önceki gönderilmiş teklif ve gerekçe kaydedilir. Eski fiyat
   ve müşteri kararı teklif geçmişinde korunur. Yeni taslak kalemleri ayrıca
   girilir; eski kalemler otomatik kopyalanmaz.

Firma sahibi/yöneticisi ve operasyon personeli tesise kabul yapabilir.
Kalite kontrol de fiziksel kontrolü başlatıp kaydedebilir. Teklif işlemleri
firma sahibi ve yöneticisiyle sınırlıdır. Firma/personel yetkileri API'de
aktif üyelik üzerinden tekrar doğrulanır.

## Müşteri kararı

Müşteri uygulamasında **Siparişlerim → sipariş detayı** üzerinden gönderilmiş
en güncel kesin teklif görünür. Taslak ve geri çekilmiş teklifler karar için
gösterilmez. Karar verilmiş veya süresi dolmuş teklifin karar düğmeleri açılmaz.
Sunucu güncel teklif ve süre kontrolünü ayrıca yapar.

- Kabul siparişi `awaiting_payment` durumuna taşır.
- Ret, isteğe bağlı gerekçeyle `price_rejected` durumuna taşır.
- Kabul/ödeme olmadan yıkama başlatılamaz. Ret sonrası işlem uygulanmaz.
- API hatasından sonra müşteri ekranı güncel durumu yeniden okur. Firma ekranı
  da taslağı yeniden yükler. Yanıt kaybında kayıtları kontrol ederek mevcut
  taslak üzerinden devam edin; uygulama işlemi otomatik yeniden göndermez.

## API kontrolleri

`DELETE /api/quotes/{quote_id}/items/{item_id}` yalnızca yetkili yöneticinin
taslak kalemini kaldırır ve güncel teklifi döndürür. Teklif ve sipariş kilitleri
gönderimle aynı sırada alınır; kalem kaldırma ile eşzamanlı gönderim eksik
teklif yayımlayamaz.

Sipariş kilidi altında aynı sipariş için ikinci kesin teklif taslağı açılması
engellenir. Teklif gönderilirken her halının yıkama kalemi, son kontrol sürümü
ve m² miktarı doğrulanır. Eksik/eski kayıtla gönderim `409` döndürür ve taslak
korunur. Bu ek kontroller API katmanındadır; SQL dosyaları değiştirilmedi.

## Doğrulama ve sınırlar

16 Kasım 2026 kontrolünde SQL 01–44 kullanan ayrı PostgreSQL üzerinde tam
backend paketi **309 passed, 1 warning** verdi. Flutter analizi temiz ve
Selma'nın güncel oturum/leke ekranlarıyla birleşimden sonra **24 test** başarılı.
Firma ve admin panellerinde ESLint ve production build
başarılı. Uyarı mevcut Starlette/httpx kullanımdan kaldırma bildirimidir.

Gerçek PostgreSQL üzerinde HTTP testleri iki halılı kabul/ret, fiyat ve ölçü
anlık görüntüleri, kontrol revizyonu, taslak düzeltme, aktif firma yetkileri,
eşzamanlı taslak açma ve gönderim/kalem kaldırma yarışını kapsar.

Tarayıcıda firma panelinden demo sipariş #5 tesise kabul edildi, kontrolü
3,1 × 2 m olarak kaydedildi, 6,2 m² × 40 TL = 248 TL teklif gönderildi.
Flutter müşteri ekranında kabul edilince hem müşteri hem firma ekranında
ödeme beklendiği doğrulandı. Demo sipariş #4 API ile ret senaryosuna hazırlandı;
300 TL teklif müşteri ekranında gerekçeyle reddedildi ve fiyat reddi görüldü.
Bu kurgusal demo kayıtları korundu.

Fotoğraf yükleme/kanıt bağları, ödeme sağlayıcısı, genel audit/bildirim ve geri
teslimatın tamamı bu paketle bitmez. Word 13–16 kapsamının bütün alt maddeleri
tamamlanmış sayılmaz. Sonraki paket fotoğraf/kanıt bağlarını bu kontrol ve
teklif sürümleriyle eşleştirmelidir. Android/iOS cihaz doğrulaması yapılmadı.
